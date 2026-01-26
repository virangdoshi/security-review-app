#!/usr/bin/env python3
"""
Quick test to check page accessibility and extract sample content
"""

import requests
from bs4 import BeautifulSoup


def test_page_access():
    """Test if we can access the Confluence page"""
    
    CONFLUENCE_URL = "https://virangdoshi.atlassian.net"
    PAGE_ID = "36175877"
    
    print(f"Testing page access: {CONFLUENCE_URL}/wiki/spaces/SD/pages/{PAGE_ID}")
    
    # Try public access first
    public_url = f"{CONFLUENCE_URL}/wiki/spaces/SD/pages/{PAGE_ID}"
    
    try:
        response = requests.get(public_url, timeout=10)
        print(f"Public access status: {response.status_code}")
        
        if response.status_code == 200:
            print("✓ Page is publicly accessible")
            
            # Parse HTML to look for images
            soup = BeautifulSoup(response.text, 'html.parser')
            
            # Look for img tags
            img_tags = soup.find_all('img')
            print(f"Found {len(img_tags)} img tags:")
            
            for i, img in enumerate(img_tags[:5]):  # Show first 5
                src = img.get('src', 'no-src')
                alt = img.get('alt', 'no-alt')
                print(f"  Img {i+1}: alt={alt}")
                if 'attachment' in src:
                    print(f"    Attachment URL: {src}")
            
        else:
            print("✗ Page requires authentication")
            
    except Exception as e:
        print(f"Error accessing page: {e}")
    
    # Try API access (will likely fail without auth)
    api_url = f"{CONFLUENCE_URL}/wiki/rest/api/content/{PAGE_ID}"
    
    try:
        response = requests.get(api_url, timeout=10)
        print(f"API access status: {response.status_code}")
        
        if response.status_code == 200:
            data = response.json()
            title = data.get('title', 'Unknown')
            print(f"✓ API accessible - Title: {title}")
        else:
            print("✗ API requires authentication")
            
    except Exception as e:
        print(f"Error with API: {e}")

if __name__ == "__main__":
    test_page_access()
