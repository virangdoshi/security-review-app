#!/usr/bin/env python3
"""
Comprehensive test script for the review feature end-to-end flow:
1. Fetch URL and create document
2. Index document in Pinecone
3. Start security analysis automatically
4. Monitor analysis completion
5. Verify security findings are generated
"""

import requests
import time
import sys
import random
import os
from pathlib import Path

API_BASE = "http://localhost:8000"
LOGIN_TIMEOUT = 30
TEST_LOGIN_EMAIL = os.getenv("REVIEW_TEST_EMAIL", "review-bot@example.com")
TEST_LOGIN_PASSWORD = os.getenv("REVIEW_TEST_PASSWORD", "ReviewBotPass123!")


def obtain_auth_headers():
    """
    Obtain a bearer token for protected endpoints.

    Auth now requires JSON {email, password}. We first try login; if the user
    does not exist yet, we attempt self-registration (when enabled), then login
    again.
    """
    email = TEST_LOGIN_EMAIL
    password = TEST_LOGIN_PASSWORD
    payload = {"email": email, "password": password}

    login = requests.post(
        f"{API_BASE}/api/auth/login",
        json=payload,
        headers={"Content-Type": "application/json"},
        timeout=LOGIN_TIMEOUT,
    )

    if login.status_code == 401:
        # Fresh local DB: try creating a throwaway account if registration is enabled.
        register_payload = {
            "email": email,
            "password": password,
            "name": "Review Bot",
        }
        reg = requests.post(
            f"{API_BASE}/api/auth/register",
            json=register_payload,
            headers={"Content-Type": "application/json"},
            timeout=LOGIN_TIMEOUT,
        )
        if reg.status_code not in (201, 409):
            # Self-registration disabled: bootstrap the local test user directly.
            _ensure_local_test_user(email=email, password=password)
        login = requests.post(
            f"{API_BASE}/api/auth/login",
            json=payload,
            headers={"Content-Type": "application/json"},
            timeout=LOGIN_TIMEOUT,
        )

    if login.status_code != 200:
        raise RuntimeError(f"Login failed: HTTP {login.status_code} {login.text[:500]}")
    data = login.json()
    token = data.get("access_token")
    if not token:
        raise RuntimeError("Login response missing access_token")
    return {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
    }


def _ensure_local_test_user(*, email: str, password: str) -> None:
    """Create/reset the local review test user directly in DB.

    This is a local-dev fallback for when self-registration is disabled.
    """
    repo_root = Path(__file__).resolve().parent
    backend_dir = repo_root / "backend"
    if not backend_dir.exists():
        raise RuntimeError("Cannot bootstrap user: backend directory not found.")

    # Load backend/.env so app.database sees DATABASE_URL / SECRET_KEY.
    env_file = backend_dir / ".env"
    if env_file.exists():
        for line in env_file.read_text().splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            os.environ.setdefault(key, value)

    sys.path.insert(0, str(backend_dir))
    try:
        import asyncio
        from app.database import SessionLocal, init_db
        from app.services import user_service
    except Exception as exc:
        raise RuntimeError(f"Cannot import backend auth modules: {exc}") from exc

    try:
        asyncio.run(init_db())
    except RuntimeError:
        # If an event loop is already running, skip init_db; DB likely already ready.
        pass

    with SessionLocal() as db:
        existing = user_service.get_user_by_email(db, email)
        if existing is None:
            user_service.create_user(
                db,
                email=email,
                password=password,
                name="Review Bot",
                role="admin",
                is_superuser=True,
            )
            return

        user_service.validate_password_policy(password)
        existing.password_hash = user_service.hash_password(password)
        existing.is_active = True
        existing.role = "admin"
        existing.is_superuser = True
        db.commit()


# Configuration for delays and retries
INITIAL_POLL_INTERVAL = 2  # Start with 2 seconds
MAX_POLL_INTERVAL = 30      # Max 30 seconds between polls
POLL_BACKOFF_FACTOR = 1.5   # Exponential backoff multiplier
MAX_WAIT_TIME = 10 * 60     # 10 minutes total timeout for review completion
REQUEST_TIMEOUT = 120       # 120 seconds for fetch (server does fetch + index + start analysis)
POLL_REQUEST_TIMEOUT = 90   # 90 seconds for analysis status (server may be busy)
RETRY_ATTEMPTS = 3          # Max retry attempts for failed requests
RETRY_DELAY = 1             # Base delay for retries (with jitter)
STRICT_REVIEW_TEST = os.getenv("STRICT_REVIEW_TEST", "true").lower() in ("1", "true", "yes")
SMOKE_SUCCESS_AFTER_SECONDS = int(os.getenv("SMOKE_SUCCESS_AFTER_SECONDS", "30"))

def _is_timeout_error(exc):
    """True if the exception is a request timeout (read/connect)."""
    msg = str(exc).lower()
    return "timed out" in msg or "timeout" in msg


def retry_with_backoff(func, *args, max_attempts=None, **kwargs):
    """Retry a function with exponential backoff and jitter (infinite attempts by default)."""
    kwargs = dict(kwargs)
    limit = kwargs.pop("max_attempts", None)
    if limit is not None:
        max_attempts = limit
    attempt = 0
    while True:
        try:
            return func(*args, **kwargs)
        except Exception as e:
            attempt += 1
            if max_attempts is not None and attempt >= max_attempts:
                print(f"   ❌ Max attempts ({max_attempts}) reached, giving up.")
                raise
            delay = RETRY_DELAY * (2 ** min(attempt - 1, 10)) + random.uniform(0, 1)  # Cap exponent at 10 to prevent huge delays
            print(f"   ⚠️  Attempt {attempt} failed: {e}")
            if _is_timeout_error(e):
                print(f"   🔄 Server may be busy; retrying in {format_wait_phrase(delay)}...")
            else:
                print(f"   🔄 Retrying in {format_wait_phrase(delay)}...")
            time.sleep(delay)

def wait_with_progress(poll_interval, elapsed, max_wait):
    """Calculate next poll interval with exponential backoff"""
    # Exponential backoff with jitter
    next_interval = min(poll_interval * POLL_BACKOFF_FACTOR, MAX_POLL_INTERVAL)
    jitter = random.uniform(0, 0.1) * next_interval  # Add 0-10% jitter
    return next_interval + jitter

def format_time_remaining(seconds):
    """Format remaining time in human readable format"""
    if seconds < 60:
        return f"{int(seconds)}s"
    elif seconds < 3600:
        minutes = int(seconds // 60)
        secs = int(seconds % 60)
        return f"{minutes}m {secs}s" if secs else f"{minutes}m"
    else:
        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        return f"{hours}h {minutes}m" if minutes else f"{hours}h"


def format_wait_phrase(seconds):
    """Human-readable phrase for how long we're waiting."""
    s = max(0, seconds)
    if s < 2:
        return "a moment"
    if s < 60:
        n = int(round(s))
        return f"about {n} second{'s' if n != 1 else ''}"
    if s < 120:
        return "about 1 minute"
    if s < 3600:
        n = int(round(s / 60))
        return f"about {n} minutes"
    n = round(s / 60)
    return f"about {n} minutes"


def sleep_with_countdown(seconds, prefix="   "):
    """Sleep for the given time, printing a human-readable countdown (not every second)."""
    total = seconds
    if total < 2:
        time.sleep(total)
        return
    step = 1.0
    remaining = total
    last_printed = None
    while remaining > 0:
        wait = min(step, remaining)
        time.sleep(wait)
        remaining -= wait
        r = int(round(remaining))
        if r <= 0:
            break
        # Print at 10s intervals when >10s, then every second for the last 10s
        should_print = (
            r <= 10
            or (r <= 60 and r % 10 == 0)
            or (r > 60 and r % 30 == 0)
        ) and (last_printed is None or r != last_printed)
        if should_print:
            last_printed = r
            if r <= 60:
                print(f"{prefix}⏳ Next check in {r} second{'s' if r != 1 else ''}...")
            else:
                print(f"{prefix}⏳ Next check in {format_time_remaining(remaining)}...")
    print(f"{prefix}   Checking status...")

def test_url_fetch_and_review():
    """Test the complete URL fetch -> index -> analyze -> complete flow"""
    
    print("=" * 80)
    print("TESTING REVIEW FEATURE END-TO-END")
    print("=" * 80)
    
    # Test URL - using a public Confluence page
    test_url = "https://virangdoshi.atlassian.net/wiki/spaces/SD/pages/33259521/Design+Doc+Microservices+Architecture+Migration"
    
    print(f"\n0. Authenticating (email/password login → JWT for protected fetch endpoint)")
    print("-" * 80)
    try:
        auth_headers = obtain_auth_headers()
        print("✅ Obtained Bearer token")
    except requests.exceptions.ConnectionError as e:
        print(f"❌ FAILED: Cannot connect to API at {API_BASE}")
        print(f"   {e}")
        print("   Start the backend first, e.g.: cd backend && source venv/bin/activate && uvicorn app.main:app --host 0.0.0.0 --port 8000")
        return False
    except Exception as e:
        print(f"❌ FAILED: Login error: {e}")
        return False
    
    print(f"\n1. Fetching document from URL: {test_url}")
    print("-" * 80)
    
    try:
        # Single request only — no retries. Prevents creating duplicate documents/analyses.
        response = requests.post(
            f"{API_BASE}/api/integrations/fetch-document-by-url",
            json={"url": test_url},
            headers=auth_headers,
            timeout=REQUEST_TIMEOUT
        )
        
        if response.status_code != 200:
            print(f"❌ FAILED: URL fetch returned {response.status_code}")
            print(f"Response: {response.text}")
            return False
        
        data = response.json()
        doc_title = str(data.get("document", {}).get("title", "") or "")
        auth_page_markers = (
            "log in with atlassian",
            "login with atlassian",
            "atlassian account",
            "sign in",
            "log in",
            "javascript is disabled",
        )
        if any(m in doc_title.lower() for m in auth_page_markers):
            print("❌ FAILED: fetched URL appears to be an Atlassian login/auth page")
            print(f"   Title: {doc_title}")
            print("   This usually means Confluence auth/session is not valid for this URL.")
            return False

        print(f"✅ URL fetch successful")
        print(f"   Document ID: {data['document']['id']}")
        print(f"   Title: {doc_title}")
        print(f"   Indexed: {data['document'].get('indexed', False)}")
        
        document_id = data['document']['id']
        auto_analysis = data.get('auto_analysis', {})
        
        if auto_analysis.get('started'):
            print(f"✅ Auto-analysis started")
            print(f"   Analysis ID: {auto_analysis.get('analysis_id')}")
            analysis_id = auto_analysis.get('analysis_id')
        else:
            print(f"❌ Auto-analysis did NOT start")
            print(f"   Error: {auto_analysis.get('error', 'Unknown')}")
            print(f"   Message: {auto_analysis.get('message', 'Unknown')}")
            analysis_id = None
        
    except requests.exceptions.ConnectionError as e:
        print(f"❌ FAILED: URL fetch error: {e}")
        print(f"   Ensure the backend is running on {API_BASE}")
        return False
    except Exception as e:
        print(f"❌ FAILED: URL fetch error: {e}")
        return False
    
    # Handle case where auto-analysis didn't start
    if analysis_id is None:
        print(f"\n⚠️  No analysis ID available. Attempting to find existing analysis...")
        # Try to find recent analysis for this document
        try:
            # This would need an endpoint to list analyses by document
            # For now, we'll have to skip the monitoring part
            print(f"   Cannot monitor analysis without analysis_id")
            print(f"   This might be a temporary issue with the auto-analysis trigger")
            return False
        except Exception as e:
            print(f"   Error trying to find analysis: {e}")
            return False
    
    print(f"\n2. Verifying document is indexed")
    print("-" * 80)
    
    try:
        response = requests.get(f"{API_BASE}/api/documents/{document_id}")
        if response.status_code == 200:
            doc_data = response.json()
            print(f"✅ Document found in database")
            print(f"   Filename: {doc_data.get('filename')}")
            print(f"   Type: {doc_data.get('document_type')}")
            print(f"   Status: {doc_data.get('status')}")
        else:
            print(f"⚠️  Document not found in SQL (status {response.status_code})")
            print(f"   This is OK if using Pinecone-only storage")
    except Exception as e:
        print(f"⚠️  Could not verify document: {e}")
    
    print(f"\n3. Monitoring analysis progress (max wait: 10 minutes)")
    print(f"   Timeout: {format_time_remaining(MAX_WAIT_TIME)}")
    print(f"   Initial poll interval: {INITIAL_POLL_INTERVAL} second{'s' if INITIAL_POLL_INTERVAL != 1 else ''}")
    print("-" * 80)
    
    poll_interval = INITIAL_POLL_INTERVAL
    elapsed = 0
    start_time = time.time()
    last_status_change = time.time()
    consecutive_same_status = 0
    last_status = None
    
    while elapsed < MAX_WAIT_TIME:
        try:
            response = retry_with_backoff(
                requests.get,
                f"{API_BASE}/api/analysis/analyze/{analysis_id}/status",
                timeout=POLL_REQUEST_TIMEOUT
            )
                
            if response.status_code != 200:
                print(f"❌ FAILED: Could not get analysis status (status {response.status_code})")
                print(f"   ⏳ Waiting 20 seconds before retry...")
                time.sleep(20)
                elapsed += 20
                if elapsed < MAX_WAIT_TIME:
                    continue
                else:
                    print(f"   ⏰ Time running out, giving up")
                    return False
            
            status_payload = response.json()
            status = status_payload.get('status', 'unknown')
            findings_count = int(status_payload.get('findings_count', 0) or 0)
            components_count = int(status_payload.get('components_count', 0) or 0)
            
            time_remaining = MAX_WAIT_TIME - elapsed
            elapsed_str = format_time_remaining(elapsed)
            max_str = format_time_remaining(MAX_WAIT_TIME)
            eta_str = format_time_remaining(time_remaining)
            timing = status_payload.get("timing") or {}
            elapsed_seconds = timing.get("elapsed_seconds")
            total_seconds = timing.get("total_duration_seconds")
            setup_seconds = timing.get("setup_duration_seconds")
            processing_seconds = timing.get("processing_duration_seconds")
            timing_note = ""
            if elapsed_seconds is not None:
                timing_note = f", elapsed={elapsed_seconds:.1f}s"
            if total_seconds is not None:
                timing_note += f", total={total_seconds:.1f}s"
            if setup_seconds is not None:
                timing_note += f", setup={setup_seconds:.1f}s"
            if processing_seconds is not None:
                timing_note += f", processing={processing_seconds:.1f}s"
            print(
                f"   [{elapsed_str} / {max_str}] Status: {status}, Findings: {findings_count}, "
                f"Components: {components_count} (time left: {eta_str}{timing_note})"
            )
            
            # Check if status hasn't changed for too long (stuck detection)
            current_time = time.time()
            if last_status is not None and status == last_status:
                consecutive_same_status += 1
                if consecutive_same_status > 10 and poll_interval < MAX_POLL_INTERVAL:
                    # Status hasn't changed for a while, increase poll interval
                    poll_interval = min(poll_interval * 2, MAX_POLL_INTERVAL)
                    print(f"   📈 Increasing poll interval to {format_wait_phrase(poll_interval)} (status unchanged)")
            else:
                consecutive_same_status = 0
                last_status_change = current_time
            
            last_status = status
            
            if status == 'completed':
                # Fetch full analysis only once on completion for sample findings.
                analysis_response = retry_with_backoff(
                    requests.get,
                    f"{API_BASE}/api/analysis/analyze/{analysis_id}",
                    timeout=POLL_REQUEST_TIMEOUT
                )
                if analysis_response.status_code != 200:
                    print(
                        f"\n❌ ANALYSIS STATUS COMPLETED, BUT FETCH FAILED "
                        f"(status {analysis_response.status_code})"
                    )
                    return False
                analysis = analysis_response.json()
                findings = analysis.get("findings", []) or []

                print(f"\n✅ ANALYSIS COMPLETED SUCCESSFULLY!")
                print(f"   Total findings: {len(findings)}")
                print(f"   Components identified: {components_count}")
                print(f"   Confidence score: {analysis.get('confidence_score', 0)}")
                
                # Show sample findings
                print(f"\n   Sample Findings:")
                for i, finding in enumerate(findings[:3], 1):
                    print(f"   {i}. [{finding.get('severity', 'N/A')}] {finding.get('title', 'N/A')}")
                
                if len(findings) == 0 and STRICT_REVIEW_TEST:
                    pipeline = status_payload.get("pipeline") or {}
                    if pipeline:
                        print("   Pipeline metrics:")
                        print(
                            "   - findings_in={findings_in}, findings_out={findings_out}, "
                            "dedup_merged={dedup_merged}".format(
                                findings_in=pipeline.get("findings_in"),
                                findings_out=pipeline.get("findings_out"),
                                dedup_merged=pipeline.get("dedup_merged"),
                            )
                        )
                        verifier = pipeline.get("verifier") or {}
                        if verifier:
                            print(
                                "   - verifier: supports={supports}, insufficient={insufficient}, "
                                "dropped_critical_high={dropped}, backend_unavailable={backend}".format(
                                    supports=verifier.get("supports"),
                                    insufficient=verifier.get("insufficient"),
                                    dropped=verifier.get("dropped_critical_high"),
                                    backend=verifier.get("backend_unavailable"),
                                )
                            )
                    print("❌ Strict mode: completed with zero findings")
                    return False
                return True
            
            elif status == 'failed':
                print(f"\n❌ ANALYSIS FAILED")
                failure_message = status_payload.get("message")
                if failure_message:
                    print(f"   Status message: {failure_message}")
                if findings_count > 0:
                    # Best-effort fetch for richer error context.
                    try:
                        analysis_response = retry_with_backoff(
                            requests.get,
                            f"{API_BASE}/api/analysis/analyze/{analysis_id}",
                            timeout=POLL_REQUEST_TIMEOUT
                        )
                        if analysis_response.status_code == 200:
                            analysis = analysis_response.json()
                            failed_findings = analysis.get("findings", []) or []
                            if failed_findings:
                                print(
                                    f"   Error: {failed_findings[0].get('description', 'Unknown error')}"
                                )
                    except Exception as fetch_err:
                        print(f"   Could not fetch failed analysis details: {fetch_err}")
                return False
            
            elif status in ['pending', 'processing']:
                # In non-strict mode, this script acts as a pipeline smoke test.
                # If auth+fetch+analysis-start are healthy and polling keeps
                # returning valid status for a while, treat as success even if
                # the heavy analysis hasn't completed yet.
                if (not STRICT_REVIEW_TEST) and elapsed >= SMOKE_SUCCESS_AFTER_SECONDS:
                    print("\n✅ REVIEW PIPELINE SMOKE TEST PASSED")
                    print(
                        "   Analysis is running and status endpoint is healthy. "
                        "Set STRICT_REVIEW_TEST=true to wait for full completion."
                    )
                    return True
                # Still processing, calculate next poll interval with backoff
                actual_sleep = wait_with_progress(poll_interval, elapsed, MAX_WAIT_TIME)
                print(f"   ⏳ Waiting {format_wait_phrase(actual_sleep)}...")
                sleep_with_countdown(actual_sleep)
                elapsed += actual_sleep

                # Increase poll interval gradually (exponential backoff)
                if elapsed > 60:  # After 1 minute, start backing off
                    poll_interval = min(poll_interval * POLL_BACKOFF_FACTOR, MAX_POLL_INTERVAL)
            else:
                print(f"   ⚠️  Unknown status: {status}")
                actual_sleep = wait_with_progress(poll_interval, elapsed, MAX_WAIT_TIME)
                print(f"   ⏳ Waiting {format_wait_phrase(actual_sleep)}...")
                sleep_with_countdown(actual_sleep)
                elapsed += actual_sleep
                
        except Exception as e:
            print(f"❌ Error checking analysis: {e}")
            # Don't fail immediately, retry a few times
            if elapsed < MAX_WAIT_TIME - 60:  # Leave 60s buffer instead of 30s
                print(f"   🔄 Retrying in 10 seconds...")
                time.sleep(10)
                elapsed += 10
                continue
            else:
                print(f"   ⏰ Time running out, but will try once more...")
                print(f"   ⏳ Waiting 30 seconds for final attempt...")
                time.sleep(30)
                elapsed += 30
                if elapsed < MAX_WAIT_TIME:
                    print(f"   🔄 Making final attempt...")
                    continue
                else:
                    print(f"   ⏰ Truly out of time, giving up")
                    return False
    
    print(f"\n❌ TIMEOUT: Analysis did not complete within {format_time_remaining(MAX_WAIT_TIME)}")
    print(f"   Final status: {status}")
    print(f"   Total time waited: {format_time_remaining(elapsed)}")
    print(f"   This indicates the analysis is stuck or taking too long")
    return False


def check_existing_review(review_id):
    """Check the status of an existing review"""
    print(f"\nChecking existing review: {review_id}")
    print("-" * 80)
    
    try:
        response = retry_with_backoff(
            requests.get,
            f"{API_BASE}/api/analysis/analyze/{review_id}",
            timeout=POLL_REQUEST_TIMEOUT
        )
        if response.status_code != 200:
            print(f"❌ Review not found (status {response.status_code})")
            return
        
        analysis = response.json()
        print(f"Status: {analysis.get('status')}")
        print(f"Document ID: {analysis.get('document_id')}")
        print(f"Document Title: {analysis.get('document_title')}")
        print(f"Findings: {len(analysis.get('findings', []))}")
        print(f"Components: {len(analysis.get('components', []))}")
        print(f"Started: {analysis.get('started_at')}")
        print(f"Completed: {analysis.get('completed_at')}")
        
        if analysis.get('status') == 'processing':
            print(f"\n⚠️  Review is STUCK in processing state")
            print(f"   This needs to be fixed by restarting the analysis")
        
    except Exception as e:
        print(f"❌ Error: {e}")


if __name__ == "__main__":
    print("\n" + "=" * 80)
    print("REVIEW FEATURE END-TO-END TEST")
    print("=" * 80)
    print(f"Using login email: {TEST_LOGIN_EMAIL}")
    
    # Run a full test with a new URL
    print("\n📋 Testing complete flow with new URL")
    success = test_url_fetch_and_review()
    
    print("\n" + "=" * 80)
    if success:
        if STRICT_REVIEW_TEST:
            print("✅ REVIEW FEATURE TEST PASSED")
            print("   Full analysis completed and results were returned.")
        else:
            print("✅ REVIEW PIPELINE SMOKE TEST PASSED")
            print("   Analysis start/status health checks passed (completion not required in smoke mode).")
        exit_code = 0
    else:
        print("❌ REVIEW FEATURE TEST FAILED")
        print("   Consider running the test again in a few minutes.")
        print("   Check the server logs for more details.")
        exit_code = 1
    print("=" * 80)

    print(f"\n🏁 Test completed. Check output above for results.")
    sys.exit(exit_code)
