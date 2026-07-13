"""
End-to-End test scenarios using Playwright
"""

from datetime import datetime

import pytest

pytest.importorskip("playwright", reason="install playwright for e2e tests")

from playwright.async_api import async_playwright


class TestE2EScenarios:
    """End-to-end tests for critical user journeys"""
    
    @pytest.fixture(scope="session")
    async def browser():
        """Launch browser for E2E tests"""
        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True)
            yield browser
            await browser.close()
    
    @pytest.fixture
    async def context(self, browser):
        """Create browser context"""
        context = await browser.new_context()
        yield context
        await context.close()
    
    @pytest.fixture
    async def page(self, context):
        """Create page"""
        page = await context.new_page()
        yield page
        await page.close()
    
    @pytest.fixture
    async def authenticated_page(self, context):
        """Create authenticated page"""
        page = await context.new_page()
        
        # Login flow
        await page.goto("http://localhost:3000/login")
        await page.fill("[data-testid='user-id-input']", "test_user")
        await page.click("[data-testid='login-button']")
        
        # Wait for redirect to dashboard
        await page.wait_for_url("**/dashboard")
        yield page
        await page.close()
    
    async def test_successful_login_authentication(self, page):
        """Test successful login and authentication flow"""
        # Navigate to login page
        await page.goto("http://localhost:3000")
        
        # Should redirect to login if not authenticated
        await page.wait_for_url("**/login")
        
        # Fill login form
        await page.fill("[data-testid='user-id-input']", "test_user")
        await page.click("[data-testid='login-button']")
        
        # Wait for successful login
        await page.wait_for_url("**/dashboard")
        
        # Verify authentication token is stored
        token = await page.evaluate("localStorage.getItem('auth_token')")
        assert token is not None
        assert len(token) > 50  # JWT tokens are long
        
        # Verify user info is displayed
        user_name = await page.text_content("[data-testid='user-name']")
        assert user_name is not None
        assert len(user_name) > 0
    
    async def test_login_failure_invalid_credentials(self, page):
        """Test login failure with invalid credentials"""
        await page.goto("http://localhost:3000/login")
        
        # Submit empty form
        await page.click("[data-testid='login-button']")
        
        # Should show validation error
        error_message = await page.text_content("[data-testid='error-message']")
        assert error_message is not None
        assert "required" in error_message.lower()
        
        # Try invalid user ID
        await page.fill("[data-testid='user-id-input']", "")
        await page.click("[data-testid='login-button']")
        
        # Should still show error
        error_message = await page.text_content("[data-testid='error-message']")
        assert error_message is not None
    
    async def test_document_upload_and_analysis_happy_path(self, authenticated_page):
        """Test happy path: document upload and analysis"""
        # Navigate to documents page
        await authenticated_page.click("[data-testid='documents-nav']")
        await authenticated_page.wait_for_url("**/documents")
        
        # Upload document
        file_input = authenticated_page.locator("[data-testid='file-input']")
        await file_input.set_input_files("test_files/sample_security_doc.pdf")
        
        # Wait for upload to complete
        await authenticated_page.wait_for_selector("[data-testid='upload-success']", timeout=10000)
        
        # Start analysis
        await authenticated_page.click("[data-testid='analyze-button']")
        
        # Wait for analysis to start
        await authenticated_page.wait_for_selector("[data-testid='analysis-status']", timeout=5000)
        
        # Verify analysis status updates
        status_element = authenticated_page.locator("[data-testid='analysis-status']")
        
        # Poll for completion (max 30 seconds)
        for _ in range(30):
            status_text = await status_element.text_content()
            if "completed" in status_text.lower():
                break
            await authenticated_page.wait_for_timeout(1000)
        else:
            pytest.fail("Analysis did not complete within timeout")
        
        # Verify analysis results are displayed
        await authenticated_page.wait_for_selector("[data-testid='analysis-results']", timeout=5000)
        
        # Check for key result sections
        results_sections = [
            "[data-testid='components-section']",
            "[data-testid='threats-section']", 
            "[data-testid='findings-section']",
            "[data-testid='risk-summary-section']"
        ]
        
        for section in results_sections:
            element = authenticated_page.locator(section)
            assert await element.count() > 0, f"Missing section: {section}"
    
    async def test_chat_interaction_with_analysis_context(self, authenticated_page):
        """Test chat interaction with analysis context"""
        # First, ensure we have an analysis
        await authenticated_page.goto("http://localhost:3000/documents")
        
        # Click on existing document or upload new one
        existing_doc = authenticated_page.locator("[data-testid='document-item']").first
        if await existing_doc.count() > 0:
            await existing_doc.click()
        else:
            # Upload a test document
            file_input = authenticated_page.locator("[data-testid='file-input']")
            await file_input.set_input_files("test_files/sample_security_doc.pdf")
            await authenticated_page.wait_for_selector("[data-testid='upload-success']")
            await authenticated_page.click("[data-testid='analyze-button']")
            await authenticated_page.wait_for_selector("[data-testid='analysis-results']", timeout=30000)
        
        # Navigate to chat
        await authenticated_page.click("[data-testid='chat-nav']")
        await authenticated_page.wait_for_url("**/chat")
        
        # Send a message about the analysis
        chat_input = authenticated_page.locator("[data-testid='chat-input']")
        await chat_input.fill("What are the main security risks identified in the analysis?")
        await authenticated_page.click("[data-testid='send-message-button']")
        
        # Wait for AI response
        await authenticated_page.wait_for_selector("[data-testid='ai-message']", timeout=15000)
        
        # Verify response is displayed
        ai_message = authenticated_page.locator("[data-testid='ai-message']").last
        response_text = await ai_message.text_content()
        assert len(response_text) > 50  # Should be a substantive response
        assert "security" in response_text.lower() or "risk" in response_text.lower()
        
        # Test follow-up question
        await chat_input.fill("Can you explain the first risk in more detail?")
        await authenticated_page.click("[data-testid='send-message-button']")
        
        # Wait for second response
        await authenticated_page.wait_for_selector("[data-testid='ai-message']", timeout=15000)
        
        # Verify conversation context is maintained
        all_ai_messages = authenticated_page.locator("[data-testid='ai-message']")
        assert await all_ai_messages.count() >= 2
    
    async def test_network_error_handling(self, authenticated_page):
        """Test application behavior during network errors"""
        # Navigate to analysis page
        await authenticated_page.goto("http://localhost:3000/documents")
        
        # Simulate network offline
        await authenticated_page.context.set_offline(True)
        
        # Try to upload document
        file_input = authenticated_page.locator("[data-testid='file-input']")
        await file_input.set_input_files("test_files/sample_security_doc.pdf")
        await authenticated_page.click("[data-testid='upload-button']")
        
        # Should show network error message
        await authenticated_page.wait_for_selector("[data-testid='network-error']", timeout=5000)
        error_message = await authenticated_page.text_content("[data-testid='network-error']")
        assert "network" in error_message.lower() or "offline" in error_message.lower()
        
        # Restore network
        await authenticated_page.context.set_offline(False)
        
        # Retry upload should work
        await authenticated_page.click("[data-testid='retry-button']")
        await authenticated_page.wait_for_selector("[data-testid='upload-success']", timeout=10000)
    
    async def test_session_timeout_and_reauth(self, page):
        """Test session timeout and re-authentication flow"""
        # Login normally
        await page.goto("http://localhost:3000/login")
        await page.fill("[data-testid='user-id-input']", "test_user")
        await page.click("[data-testid='login-button']")
        await page.wait_for_url("**/dashboard")
        
        # Clear auth token to simulate session timeout
        await page.evaluate("localStorage.removeItem('auth_token')")
        
        # Try to access protected page
        await page.goto("http://localhost:3000/documents")
        
        # Should redirect to login
        await page.wait_for_url("**/login")
        
        # Should show session timeout message
        timeout_message = await page.text_content("[data-testid='session-timeout-message']")
        assert "timeout" in timeout_message.lower() or "expired" in timeout_message.lower()
        
        # Re-authenticate should work
        await page.fill("[data-testid='user-id-input']", "test_user")
        await page.click("[data-testid='login-button']")
        await page.wait_for_url("**/dashboard")
        
        # Should be able to access protected pages again
        await page.goto("http://localhost:3000/documents")
        await page.wait_for_url("**/documents")
    
    async def test_responsive_design_mobile_viewport(self, browser):
        """Test responsive design on mobile viewport"""
        # Create mobile context
        mobile_context = await browser.new_context(
            viewport={'width': 375, 'height': 667},  # iPhone SE
            user_agent='Mozilla/5.0 (iPhone; CPU iPhone OS 14_0 like Mac OS X)'
        )
        mobile_page = await mobile_context.new_page()
        
        try:
            # Login on mobile
            await mobile_page.goto("http://localhost:3000/login")
            await mobile_page.fill("[data-testid='user-id-input']", "test_user")
            await mobile_page.click("[data-testid='login-button']")
            await mobile_page.wait_for_url("**/dashboard")
            
            # Verify mobile navigation
            mobile_nav = mobile_page.locator("[data-testid='mobile-nav']")
            assert await mobile_nav.count() > 0
            
            # Test mobile menu toggle
            menu_button = mobile_page.locator("[data-testid='mobile-menu-button']")
            if await menu_button.count() > 0:
                await menu_button.click()
                await mobile_page.wait_for_selector("[data-testid='mobile-menu-open']")
            
            # Test document upload on mobile
            await mobile_page.click("[data-testid='documents-nav']")
            await mobile_page.wait_for_url("**/documents")
            
            # Verify mobile upload interface
            mobile_upload = mobile_page.locator("[data-testid='mobile-file-upload']")
            assert await mobile_upload.count() > 0
            
        finally:
            await mobile_context.close()
    
    async def test_accessibility_compliance(self, authenticated_page):
        """Test basic accessibility compliance"""
        # Navigate to main dashboard
        await authenticated_page.goto("http://localhost:3000/dashboard")
        
        # Check for proper heading hierarchy
        h1_elements = authenticated_page.locator("h1")
        assert await h1_elements.count() > 0, "Page should have at least one H1 element"
        
        # Check for alt text on images
        images_without_alt = await authenticated_page.evaluate("""
            () => {
                const images = document.querySelectorAll('img');
                return Array.from(images).filter(img => !img.alt && img.alt !== '').length;
            }
        """)
        assert len(images_without_alt) == 0, "All images should have alt text"
        
        # Check for proper form labels
        form_inputs = authenticated_page.locator("input, select, textarea")
        input_count = await form_inputs.count()
        
        if input_count > 0:
            # Verify inputs have labels or aria-labels
            unlabeled_inputs = await authenticated_page.evaluate("""
                () => {
                    const inputs = document.querySelectorAll('input, select, textarea');
                    return Array.from(inputs).filter(input => {
                        const hasLabel = document.querySelector(`label[for="${input.id}"]`);
                        const hasAriaLabel = input.getAttribute('aria-label');
                        const hasAriaLabelledBy = input.getAttribute('aria-labelledby');
                        return !hasLabel && !hasAriaLabel && !hasAriaLabelledBy;
                    }).length;
                }
            """)
            assert unlabeled_inputs == 0, "All form inputs should have proper labels"
        
        # Test keyboard navigation
        await authenticated_page.keyboard.press('Tab')
        focused_element = await authenticated_page.evaluate("document.activeElement.tagName")
        assert focused_element in ['BUTTON', 'INPUT', 'A', 'SELECT', 'TEXTAREA'], "Focusable elements should be keyboard accessible"
    
    async def test_performance_load_times(self, page):
        """Test page load performance"""
        # Measure dashboard load time
        start_time = datetime.now()
        
        await page.goto("http://localhost:3000/login")
        await page.fill("[data-testid='user-id-input']", "test_user")
        await page.click("[data-testid='login-button']")
        await page.wait_for_url("**/dashboard")
        
        load_time = (datetime.now() - start_time).total_seconds()
        assert load_time < 5.0, f"Dashboard load time should be under 5 seconds, took {load_time}s"
        
        # Test document list load time
        start_time = datetime.now()
        await page.goto("http://localhost:3000/documents")
        await page.wait_for_selector("[data-testid='document-list']", timeout=10000)
        
        doc_list_load_time = (datetime.now() - start_time).total_seconds()
        assert doc_list_load_time < 3.0, f"Document list should load under 3 seconds, took {doc_list_load_time}s"
    
    async def test_error_boundary_handling(self, authenticated_page):
        """Test error boundary handling for JavaScript errors"""
        # Set up error monitoring
        errors = []
        
        authenticated_page.on("pageerror", lambda error: errors.append(error))
        
        # Navigate to different pages to trigger potential errors
        pages_to_test = [
            "/dashboard",
            "/documents", 
            "/chat",
            "/settings"
        ]
        
        for page_path in pages_to_test:
            await authenticated_page.goto(f"http://localhost:3000{page_path}")
            await authenticated_page.wait_for_load_state("networkidle")
        
        # Check for unhandled errors
        assert len(errors) == 0, f"Page should not have unhandled JavaScript errors: {errors}"
        
        # Test graceful degradation when features fail
        await authenticated_page.goto("http://localhost:3000/documents")
        
        # Simulate a component failure by injecting error
        await authenticated_page.evaluate("""
            // Simulate a component error
            window.simulateComponentError = true;
        """)
        
        # Page should still be functional
        await authenticated_page.wait_for_selector("[data-testid='document-list']", timeout=5000)
        
        # Should show fallback UI
        fallback_ui = authenticated_page.locator("[data-testid='error-fallback']")
        if await fallback_ui.count() > 0:
            fallback_text = await fallback_ui.text_content()
            assert "error" in fallback_text.lower() or "unavailable" in fallback_text.lower()
