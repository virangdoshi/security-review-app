#!/usr/bin/env python3
"""
Simple test to fetch and analyze the Confluence page for images
"""

import os

import requests
from bs4 import BeautifulSoup
from requests.auth import HTTPBasicAuth


def analyze_confluence_page():
    """Analyze the specific Confluence page for images"""
    
    # Configuration
    CONFLUENCE_URL = "https://virangdoshi.atlassian.net"
    PAGE_ID = "36175877"
    
    # Get credentials from environment
    username = os.getenv('CONFLUENCE_USERNAME')
    api_token = os.getenv('CONFLUENCE_API_TOKEN')
    
    if not username or not api_token:
        print("Please set CONFLUENCE_USERNAME and CONFLUENCE_API_TOKEN environment variables")
        return
    
    print(f"Analyzing Confluence page: {CONFLUENCE_URL}/wiki/spaces/SD/pages/{PAGE_ID}")
    
    try:
        # Fetch page content
        url = f"{CONFLUENCE_URL}/wiki/rest/api/content/{PAGE_ID}"
        params = {'expand': 'body.storage,version'}
        
        response = requests.get(
            url,
            auth=HTTPBasicAuth(username, api_token),
            params=params,
            timeout=30
        )
        
        if response.status_code != 200:
            print(f"Failed to fetch page: {response.status_code}")
            print(f"Response: {response.text[:500]}")
            return
        
        data = response.json()
        title = data.get('title', 'Unknown')
        content = data.get('body', {}).get('storage', {}).get('value', '')
        
        print(f"\nPage Title: {title}")
        print(f"Content Length: {len(content)} characters")
        
        # Parse with BeautifulSoup
        soup = BeautifulSoup(content, 'lxml-xml')
        
        # Find all image macros
        image_macros = soup.find_all('ac:image')
        print(f"\nFound {len(image_macros)} image macros:")
        
        for i, img_macro in enumerate(image_macros):
            print(f"\n  Image {i+1}:")
            
            # Get filename
            filename_elem = img_macro.find('ri:filename')
            if filename_elem:
                filename = filename_elem.get('value', 'unknown')
                print(f"    Filename: {filename}")
            else:
                print("    No filename found")
            
            # Get any other attributes
            ri_attachment = img_macro.find('ri:attachment')
            if ri_attachment:
                attachment_name = ri_attachment.get('ri:filename', ri_attachment.get('name', 'unknown'))
                print(f"    Attachment: {attachment_name}")
            
            # Check for width/height
            width = img_macro.get('width')
            height = img_macro.get('height')
            if width or height:
                print(f"    Dimensions: {width or 'auto'} x {height or 'auto'}")
        
        # Also look for regular img tags
        img_tags = soup.find_all('img')
        if img_tags:
            print(f"\nFound {len(img_tags)} regular img tags:")
            for i, img in enumerate(img_tags[:5]):  # Show first 5
                src = img.get('src', 'no-src')
                alt = img.get('alt', 'no-alt')
                print(f"  Img {i+1}: src={src[:100]}..., alt={alt}")
        
        # Show a snippet of the content around images
        if image_macros:
            print(f"\nContent snippet around first image:")
            first_img = str(image_macros[0])
            idx = content.find(first_img)
            if idx != -1:
                start = max(0, idx - 100)
                end = min(len(content), idx + len(first_img) + 100)
                snippet = content[start:end]
                print(f"  ...{snippet}...")
        
        # Test image download for one image
        if image_macros and filename_elem:
            print(f"\nTesting image download for: {filename}")
            test_image_download(CONFLUENCE_URL, username, api_token, filename)
        
    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()

def test_image_download(base_url, username, api_token, filename):
    """Test downloading an image"""
    
    try:
        # Try different download URL patterns
        urls_to_try = [
            f"{base_url}/wiki/download/attachments/{filename}",
            f"{base_url}/wiki/download/temp/{filename}",
            f"{base_url}/wiki/images/{filename}",
        ]
        
        for url in urls_to_try:
            print(f"  Trying: {url}")
            
            response = requests.get(
                url,
                auth=HTTPBasicAuth(username, api_token),
                timeout=10
            )
            
            print(f"    Status: {response.status_code}")
            print(f"    Content-Type: {response.headers.get('content-type', 'unknown')}")
            print(f"    Size: {len(response.content)} bytes")
            
            if response.status_code == 200:
                # Check if it's actually an image
                content_type = response.headers.get('content-type', '')
                if 'image' in content_type:
                    print(f"    ✓ Successfully downloaded image!")
                    return True
                else:
                    print(f"    ✗ Not an image (content-type: {content_type})")
            else:
                print(f"    ✗ Failed to download")
        
        print(f"    ✗ Could not download image with any URL pattern")
        return False
        
    except Exception as e:
        print(f"    Error downloading image: {e}")
        return False

if __name__ == "__main__":
    analyze_confluence_page()
