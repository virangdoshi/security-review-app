#!/usr/bin/env python3
"""
Complete test setup for ConfluenceImageProcessor

This script shows how to test the processor and set up credentials.
"""

import sys


def setup_credentials_guide():
    """Show how to set up credentials"""
    
    print("=== ConfluenceImageProcessor Setup Guide ===\n")
    
    print("1. Get your Confluence API token:")
    print("   - Go to: https://id.atlassian.com/manage-profile/security/api-tokens")
    print("   - Click 'Create API token'")
    print("   - Give it a name like 'Image Processor'")
    print("   - Copy the token\n")
    
    print("2. Set environment variables:")
    print("   export CONFLUENCE_USERNAME='your-email@example.com'")
    print("   export CONFLUENCE_API_TOKEN='your-api-token'\n")
    
    print("3. Or create a .env file:")
    print("   CONFLUENCE_USERNAME=your-email@example.com")
    print("   CONFLUENCE_API_TOKEN=your-api-token\n")
    
    print("4. Test with your page:")
    print("   python test_confluence_image_processor.py\n")

def test_processor_logic():
    """Test the processor logic with mock data"""
    
    print("=== Testing Processor Logic ===\n")
    
    # Import the processor
    sys.path.append('/home/virang/Documents/Github/new-proj/backend')
    
    try:
        from services.confluence_image_processor import \
            ConfluenceImageProcessor

        # Create mock clients
        class MockConfluenceClient:
            def __init__(self):
                self.base_url = "https://virangdoshi.atlassian.net"
                self.username = "test"
                self.api_token = "test"
        
        class MockPineconeIndex:
            def __init__(self):
                self.vectors = []
            
            def upsert(self, vectors, namespace=None):
                self.vectors.extend(vectors)
                for v in vectors:
                    print(f"  ✓ Stored vector: {v['id']} ({len(v['values'])} dimensions)")
                    print(f"    Metadata: {v['metadata']}")
                return True
        
        # Initialize processor
        confluence_client = MockConfluenceClient()
        pinecone_index = MockPineconeIndex()
        
        print("Initializing ConfluenceImageProcessor...")
        processor = ConfluenceImageProcessor(confluence_client, pinecone_index)
        
        # Test with sample HTML
        sample_html = '''
        <div>
            <h2>Cloud Migration Architecture</h2>
            <p>Here is our migration architecture:</p>
            <ac:image><ri:filename value="cloud-architecture.png"/></ac:image>
            <p>Network diagram:</p>
            <ac:image><ri:filename value="network-diagram.jpg"/></ac:image>
            <p>Icon:</p>
            <ac:image><ri:filename value="icon.png"/></ac:image>
        </div>
        '''
        
        from bs4 import BeautifulSoup
        soup = BeautifulSoup(sample_html, 'lxml-xml')
        
        print(f"\nProcessing page with sample images...")
        result = processor.process_page_images("36306945", soup)
        
        print(f"\nResult: {result} images processed")
        print(f"Vectors stored: {len(pinecone_index.vectors)}")
        
        # Show filtering logic
        print(f"\nFiltering test:")
        test_filenames = [
            "cloud-architecture.png",     # Should process
            "network-diagram.jpg",        # Should process  
            "icon.png",                   # Should be filtered out
            "spacer.gif",                 # Should be filtered out
            "bullet.png",                 # Should be filtered out
            "chart.png",                  # Should process
        ]
        
        for filename in test_filenames:
            is_icon = processor._is_likely_icon(filename)
            status = "FILTERED" if is_icon else "PROCESS"
            print(f"  {filename:20} -> {status}")
        
        print(f"\n✓ Processor logic test completed successfully!")
        
    except Exception as e:
        print(f"✗ Error testing processor: {e}")
        import traceback
        traceback.print_exc()

def show_memory_management():
    """Show memory management features"""
    
    print("\n=== Memory Management Features ===\n")
    
    print("✓ Images downloaded to io.BytesIO (RAM only)")
    print("✓ PIL Image objects closed after processing")
    print("✓ Byte streams closed after use")
    print("✓ CLIP embeddings generated with torch.no_grad()")
    print("✓ Automatic garbage collection recommended")
    print("✓ Size limits: >10MB files skipped")
    print("✓ Dimension limits: >4096px resized")
    print("✓ Small images: <50px filtered out")

def show_integration_example():
    """Show how to integrate into existing pipeline"""
    
    print("\n=== Integration Example ===\n")
    
    code_example = '''
# In your existing ConfluenceFetcher class
from services.confluence_image_processor import ConfluenceImageProcessor
import gc
from bs4 import BeautifulSoup

class EnhancedConfluenceFetcher(ConfluenceFetcher):
    def __init__(self, integration_name, config, db_session=None, vector_service=None):
        super().__init__(integration_name, config, db_session, vector_service)
        
        # Initialize image processor
        self.image_processor = ConfluenceImageProcessor(
            confluence_client=self,  # Pass self as client
            pinecone_index=vector_service.index  # Pass Pinecone index
        )
    
    def _convert_confluence_page(self, page):
        # Existing text processing
        doc = super()._convert_confluence_page(page)
        
        if doc:
            # Process images
            page_id = page.get('id')
            body = page.get('body', {}).get('storage', {}).get('value', '')
            soup = BeautifulSoup(body, 'lxml-xml')
            
            try:
                # Process images with memory safety
                image_count = self.image_processor.process_page_images(page_id, soup)
                logger.info(f"Processed {image_count} images from page {page_id}")
                
            except MemoryError:
                logger.warning(f"Memory error processing images for page {page_id}")
                gc.collect()  # Force cleanup
                
            except Exception as e:
                logger.error(f"Error processing images for page {page_id}: {e}")
        
        return doc
'''
    
    print("Add this to your existing ConfluenceFetcher:")
    print(code_example)

if __name__ == "__main__":
    setup_credentials_guide()
    test_processor_logic()
    show_memory_management()
    show_integration_example()
    
    print("\n=== Ready to Test ===\n")
    print("1. Set your Confluence credentials")
    print("2. Run: python test_confluence_image_processor.py")
    print("3. Check the results for your page: https://virangdoshi.atlassian.net/wiki/spaces/SD/pages/36175877")
