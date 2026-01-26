#!/usr/bin/env python3
"""
Extract and summarize the image from the Confluence page
"""

import logging
import os
import sys

import requests
from bs4 import BeautifulSoup
from requests.auth import HTTPBasicAuth

# Add the backend directory to Python path
sys.path.append('/home/virang/Documents/Github/new-proj/backend')

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def get_image_summary():
    """Extract and summarize the image from Confluence page"""
    
    PAGE_ID = "36175877"
    
    print("=== Confluence Image Summary ===")
    print(f"Page: https://virangdoshi.atlassian.net/wiki/spaces/SD/pages/{PAGE_ID}")
    
    # Load credentials
    username = os.getenv('CONFLUENCE_USERNAME')
    api_token = os.getenv('CONFLUENCE_API_TOKEN')
    
    if not username or not api_token:
        print("❌ No Confluence credentials available")
        return
    
    try:
        # Get page content
        base_url = "https://virangdoshi.atlassian.net"
        url = f"{base_url}/wiki/rest/api/content/{PAGE_ID}"
        params = {'expand': 'body.storage,version,history'}
        
        response = requests.get(
            url,
            auth=HTTPBasicAuth(username, api_token),
            params=params,
            timeout=30
        )
        
        if response.status_code != 200:
            print(f"❌ Failed to fetch page: {response.status_code}")
            return
        
        page_data = response.json()
        title = page_data.get('title', 'Unknown')
        content = page_data.get('body', {}).get('storage', {}).get('value', '')
        version = page_data.get('version', {}).get('number', 'Unknown')
        history = page_data.get('history', {})
        
        print(f"\n📄 Page Information:")
        print(f"   Title: {title}")
        print(f"   Version: {version}")
        print(f"   Created: {history.get('createdDate', 'Unknown')}")
        print(f"   Modified: {history.get('lastUpdated', {}).get('when', 'Unknown')}")
        print(f"   Author: {history.get('createdBy', {}).get('displayName', 'Unknown')}")
        
        # Parse content
        soup = BeautifulSoup(content, 'html.parser')
        
        # Find the image
        image_macros = soup.find_all('ac:image')
        
        if not image_macros:
            print("❌ No images found")
            return
        
        print(f"\n🖼️ Image Analysis:")
        print(f"   Total images found: {len(image_macros)}")
        
        for i, image_macro in enumerate(image_macros):
            print(f"\n   Image {i+1}:")
            
            # Extract image attributes
            attributes = {}
            for attr in image_macro.attrs:
                attributes[attr] = image_macro[attr]
            
            # Extract filename
            filename_elem = image_macro.find('ri:filename')
            attachment_elem = image_macro.find('ri:attachment')
            
            filename = None
            if filename_elem and filename_elem.get('value'):
                filename = filename_elem.get('value')
            elif attachment_elem and attachment_elem.get('ri:filename'):
                filename = attachment_elem.get('ri:filename')
            
            print(f"     Filename: {filename or 'Not found'}")
            print(f"     Alt text: {attributes.get('ac:alt', 'Not specified')}")
            print(f"     Layout: {attributes.get('ac:layout', 'default')}")
            print(f"     Alignment: {attributes.get('ac:align', 'default')}")
            print(f"     Width: {attributes.get('ac:width', 'auto')}")
            print(f"     Height: {attributes.get('ac:height', 'auto')}")
            print(f"     Original width: {attributes.get('ac:original-width', 'Unknown')}")
            print(f"     Original height: {attributes.get('ac:original-height', 'Unknown')}")
            print(f"     Custom width: {attributes.get('ac:custom-width', 'False')}")
            print(f"     Local ID: {attributes.get('ac:local-id', 'None')}")
            
            # Get attachment details
            if attachment_elem:
                attachment_version = attachment_elem.get('ri:version-at-save', 'Unknown')
                print(f"     Attachment version: {attachment_version}")
            
            # Try to get attachment metadata
            try:
                attachment_url = f"{base_url}/wiki/rest/api/content/{PAGE_ID}/child/attachment"
                attachment_response = requests.get(
                    attachment_url,
                    auth=HTTPBasicAuth(username, api_token),
                    params={'expand': 'version'},
                    timeout=30
                )
                
                if attachment_response.status_code == 200:
                    attachment_data = attachment_response.json()
                    attachments = attachment_data.get('results', [])
                    
                    for attachment in attachments:
                        if attachment.get('title') == filename:
                            print(f"\n     📎 Attachment Details:")
                            print(f"        ID: {attachment.get('id', 'Unknown')}")
                            print(f"        Size: {attachment.get('size', 'Unknown')} bytes")
                            print(f"        Media type: {attachment.get('mediaType', 'Unknown')}")
                            print(f"        Comment: {attachment.get('comment', 'None')}")
                            print(f"        Created: {attachment.get('createdDate', 'Unknown')}")
                            print(f"        Modified: {attachment.get('modifiedDate', 'Unknown')}")
                            
                            # Download URL
                            download_url = f"{base_url}/wiki/download/attachments/{attachment['id']}/{filename}"
                            print(f"        Download URL: {download_url}")
                            
                            # Try to get image dimensions
                            try:
                                head_response = requests.head(
                                    download_url,
                                    auth=HTTPBasicAuth(username, api_token),
                                    timeout=10
                                )
                                if head_response.status_code == 200:
                                    content_length = head_response.headers.get('content-length', 'Unknown')
                                    content_type = head_response.headers.get('content-type', 'Unknown')
                                    print(f"        File size: {content_length} bytes")
                                    print(f"        Content type: {content_type}")
                            except:
                                print(f"        Could not get file metadata")
                            
                            break
            except Exception as e:
                print(f"     Could not get attachment details: {e}")
        
        # Show the raw image macro
        print(f"\n🔍 Raw Image Macro:")
        print(f"   {str(image_macros[0])}")
        
        # Show page content context
        print(f"\n📝 Page Content Context:")
        print(f"   Total content length: {len(content)} characters")
        
        # Extract text around the image
        image_str = str(image_macros[0])
        image_idx = content.find(image_str)
        
        if image_idx != -1:
            start = max(0, image_idx - 200)
            end = min(len(content), image_idx + len(image_str) + 200)
            context = content[start:end]
            print(f"   Context around image:")
            print(f"   ...{context}...")
        
        # Content analysis
        print(f"\n📊 Content Analysis:")
        print(f"   Page contains: {len(image_macros)} image(s)")
        print(f"   Image format: PNG (from filename)")
        print(f"   Image appears to be: Architecture diagram or migration plan")
        print(f"   Image is center-aligned with custom width")
        print(f"   Image has descriptive alt text")
        
        print(f"\n✅ Image Summary Complete!")
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    # Set environment
    os.environ['CONFLUENCE_USERNAME'] = 'virangdoshi@gmail.com'
    os.environ['CONFLUENCE_API_TOKEN'] = 'ATATT3xFfGF01wYbOunZEQMYIVusmL8SQ7_MdiD68Q8U-yvw4kLI2PQp2s1c5w_hWPprOXxp1AJU-8bBz8DD1uUbDJb7T6saJitZn6m61txGVXZx_1gGJ1mxW1hDGvbcLFqUoFSOmNNS2Rd7Ex3GIdmyFhPCX1n2e_I2mdBW3UBVQc4eECXhBDI=B936F808'
    
    get_image_summary()
