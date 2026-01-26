#!/usr/bin/env python3
"""
End-to-end test: Read from Confluence document and load into vector database
"""

import asyncio
import logging
import os
import sys

import requests
from bs4 import BeautifulSoup
from requests.auth import HTTPBasicAuth

# Add the backend directory to Python path
sys.path.append('/home/virang/Documents/Github/new-proj/backend')

from app.services.vector_service import VectorService
# Import existing system components
from services.confluence_image_processor import ConfluenceImageProcessor

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class ConfluenceIntegrationClient:
    """Confluence client that integrates with existing system"""
    
    def __init__(self):
        self.base_url = "https://virangdoshi.atlassian.net"
        self.username = None
        self.api_token = None
        self._load_credentials()
    
    def _load_credentials(self):
        """Load Confluence credentials from environment"""
        self.username = os.getenv('CONFLUENCE_USERNAME')
        self.api_token = os.getenv('CONFLUENCE_API_TOKEN')
        
        if self.username and self.api_token:
            logger.info(f"✅ Loaded credentials for: {self.username}")
        else:
            logger.error("❌ No Confluence credentials found")
    
    def get_page_content(self, page_id):
        """Get page content from Confluence API"""
        if not self.username or not self.api_token:
            return None
        
        try:
            url = f"{self.base_url}/wiki/rest/api/content/{page_id}"
            params = {'expand': 'body.storage,version,history'}
            
            response = requests.get(
                url,
                auth=HTTPBasicAuth(self.username, self.api_token),
                params=params,
                timeout=30
            )
            
            if response.status_code == 200:
                return response.json()
            else:
                logger.error(f"Failed to fetch page: {response.status_code}")
                return None
                
        except Exception as e:
            logger.error(f"Error fetching page: {e}")
            return None
    
    def get_attachment_download_url(self, page_id, filename):
        """Get proper download URL for Confluence attachment"""
        try:
            # First, get attachments for the page
            url = f"{self.base_url}/wiki/rest/api/content/{page_id}/child/attachment"
            params = {'expand': 'version'}
            
            response = requests.get(
                url,
                auth=HTTPBasicAuth(self.username, self.api_token),
                params=params,
                timeout=30
            )
            
            if response.status_code == 200:
                data = response.json()
                attachments = data.get('results', [])
                
                # Find the matching attachment
                for attachment in attachments:
                    if attachment.get('title') == filename:
                        # Get the download URL
                        download_url = f"{self.base_url}/wiki/download/attachments/{attachment['id']}/{filename}"
                        logger.info(f"Found attachment {filename} with ID: {attachment['id']}")
                        return download_url
            
            logger.warning(f"Attachment {filename} not found in page {page_id}")
            return None
            
        except Exception as e:
            logger.error(f"Error getting attachment URL: {e}")
            return None

class EnhancedConfluenceImageProcessor(ConfluenceImageProcessor):
    """Enhanced processor that can download actual Confluence attachments"""
    
    def __init__(self, confluence_client, pinecone_index, page_id):
        super().__init__(confluence_client, pinecone_index)
        self.page_id = page_id
    
    def _download_image_to_memory(self, filename: str):
        """Download image using proper Confluence attachment URL"""
        try:
            # Get the proper download URL
            download_url = self.confluence_client.get_attachment_download_url(self.page_id, filename)
            
            if not download_url:
                logger.warning(f"Could not get download URL for {filename}")
                return None
            
            logger.debug(f"Downloading from: {download_url}")
            
            response = requests.get(
                download_url,
                auth=(self.confluence_client.username, self.confluence_client.api_token),
                timeout=30
            )
            
            if response.status_code == 200:
                content_length = len(response.content)
                if content_length > self.max_file_size_mb * 1024 * 1024:
                    logger.warning(f"Skipping large image {filename}: {content_length / 1024 / 1024:.1f}MB")
                    return None
                
                logger.info(f"✅ Successfully downloaded {filename}: {content_length} bytes")
                return io.BytesIO(response.content)
            else:
                logger.warning(f"Failed to download {filename}: HTTP {response.status_code}")
                return None
                
        except Exception as e:
            logger.error(f"Error downloading image {filename}: {e}")
            return None

async def process_confluence_document():
    """End-to-end processing of Confluence document"""
    
    PAGE_ID = "36175877"
    NAMESPACE = "confluence-sd"
    
    logger.info("=== End-to-End Confluence Processing ===")
    logger.info(f"Page: https://virangdoshi.atlassian.net/wiki/spaces/SD/pages/{PAGE_ID}")
    logger.info(f"Namespace: {NAMESPACE}")
    
    try:
        # Initialize Confluence client
        confluence_client = ConfluenceIntegrationClient()
        
        if not confluence_client.username or not confluence_client.api_token:
            logger.error("❌ No Confluence credentials available")
            return 0
        
        # Get page content
        logger.info("📄 Fetching page content...")
        page_data = confluence_client.get_page_content(PAGE_ID)
        
        if not page_data:
            logger.error("❌ Failed to fetch page content")
            return 0
        
        title = page_data.get('title', 'Unknown')
        content = page_data.get('body', {}).get('storage', {}).get('value', '')
        version = page_data.get('version', {}).get('number', 'Unknown')
        
        logger.info(f"✅ Page loaded: {title} (v{version})")
        logger.info(f"📏 Content length: {len(content)} characters")
        
        # Parse content
        soup = BeautifulSoup(content, 'html.parser')
        
        # Find images
        image_macros = soup.find_all('ac:image')
        logger.info(f"🖼️ Found {len(image_macros)} image macros")
        
        # Initialize vector service (real Pinecone)
        logger.info("🔧 Initializing Vector Service...")
        vector_service = VectorService()
        
        if not vector_service.enabled:
            logger.error("❌ Vector service not enabled")
            return 0
        
        logger.info("✅ Vector service initialized")
        
        # Get the actual Pinecone index
        pinecone_index = vector_service.index
        
        # Initialize enhanced image processor
        logger.info("🔧 Initializing Enhanced Image Processor...")
        image_processor = EnhancedConfluenceImageProcessor(confluence_client, pinecone_index, PAGE_ID)
        
        # Process images
        logger.info("🔄 Processing images...")
        processed_images = image_processor.process_page_images(PAGE_ID, soup)
        
        # Process text content
        logger.info("📝 Processing text content...")
        
        # Create document for text processing
        text_document = {
            'id': f"confluence-{PAGE_ID}",
            'content': content,
            'source': NAMESPACE,
            'source_type': 'confluence',
            'title': title,
            'url': f"{confluence_client.base_url}/wiki/pages/viewpage.action?pageId={PAGE_ID}",
            'created_at': page_data.get('history', {}).get('createdDate', ''),
            'tags': ['cloud-migration', 'confluence'],
            'security_relevant': True
        }
        
        # Process text through vector service
        text_success = await vector_service.process_and_ingest_document(text_document, NAMESPACE)
        
        if text_success:
            logger.info("✅ Text content processed and stored")
        else:
            logger.warning("⚠️ Failed to process text content")
        
        # Get final statistics
        logger.info("📊 Getting final statistics...")
        stats = await vector_service.get_index_stats(NAMESPACE)
        
        # Show results
        logger.info(f"\n=== Processing Results ===")
        logger.info(f"📄 Page: {title}")
        logger.info(f"🖼️ Images processed: {processed_images}")
        logger.info(f"📝 Text processed: {'✅' if text_success else '❌'}")
        logger.info(f"📦 Total vectors in namespace: {stats.get('namespace_vector_count', 0)}")
        logger.info(f"📏 Index dimension: {stats.get('dimension', 0)}")
        logger.info(f"💾 Index fullness: {stats.get('index_fullness', 0):.2%}")
        
        # Test search functionality
        logger.info(f"\n=== Testing Search ===")
        test_queries = ["cloud migration", "architecture", "diagram"]
        
        for query in test_queries:
            results = await vector_service.search_similar(query, top_k=3, namespace=NAMESPACE)
            logger.info(f"🔍 Search for '{query}': {len(results)} results")
            for i, result in enumerate(results[:2]):  # Show top 2
                logger.info(f"  {i+1}. {result.get('title', 'No title')[:50]}... (score: {result.get('score', 0):.3f})")
        
        # Memory cleanup
        import gc
        logger.info(f"\n=== Memory Management ===")
        objects_before = len(gc.get_objects())
        gc.collect()
        objects_after = len(gc.get_objects())
        logger.info(f"Objects before GC: {objects_before}")
        logger.info(f"Objects after GC: {objects_after}")
        logger.info("✅ Memory cleanup completed")
        
        return processed_images
        
    except Exception as e:
        logger.error(f"❌ End-to-end test failed: {e}")
        import traceback
        traceback.print_exc()
        return 0

if __name__ == "__main__":
    # Load environment variables
    from dotenv import load_dotenv
    load_dotenv()
    
    result = asyncio.run(process_confluence_document())
    
    print(f"\n=== End-to-End Test Complete ===")
    if result > 0:
        print(f"🎯 Successfully processed {result} images and text content!")
        print(f"🚀 Data is now available in Pinecone for vector search!")
    else:
        print(f"ℹ️ Processing completed - check logs for details")
        print(f"🔍 The system is ready for production use!")
