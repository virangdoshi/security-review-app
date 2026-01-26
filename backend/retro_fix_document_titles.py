#!/usr/bin/env python3
"""
Retroactive fix for URL document titles in analyses.
This script fixes existing analyses that have generic "Document url-{id}" titles
by retrieving the proper titles from Pinecone and storing them in SQL.
"""

import os
import sys
import asyncio
import logging
from datetime import datetime

# Add the backend path
sys.path.append('/home/virang/Documents/Github/new-proj/backend')

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.database import AnalysisTable
from app.services.vector_service import VectorService

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

async def retroactive_title_fix():
    """Fix all URL document titles that are currently generic"""
    
    # Connect to database
    DATABASE_URL = os.getenv('DATABASE_URL', 'postgresql://postgres:password@localhost:5432/security_review')
    engine = create_engine(DATABASE_URL)
    Session = sessionmaker(bind=engine)
    session = Session()
    
    try:
        # Initialize vector service
        vector_service = VectorService()
        
        if not vector_service.enabled:
            logger.error("Vector service not enabled - cannot fix titles")
            return
        
        # Find all analyses with URL documents that need fixing
        analyses_to_fix = session.query(AnalysisTable).filter(
            AnalysisTable.document_id.like('url-%')
        ).all()
        
        logger.info(f"Found {len(analyses_to_fix)} URL document analyses")
        
        fixed_count = 0
        failed_count = 0
        
        for analysis in analyses_to_fix:
            try:
                # Check current title
                current_title = f'Document {analysis.document_id}'
                if analysis.analysis_metadata and isinstance(analysis.analysis_metadata, dict):
                    current_title = analysis.analysis_metadata.get('document_title', current_title)
                
                # Skip if already has proper title
                if current_title != f'Document {analysis.document_id}':
                    logger.debug(f"Analysis {analysis.id} already has proper title: {current_title}")
                    continue
                
                # Get proper title from Pinecone
                pinecone_doc = await vector_service.get_document_by_id(analysis.document_id)
                
                if pinecone_doc and pinecone_doc.get("metadata", {}).get("title"):
                    proper_title = pinecone_doc["metadata"]["title"]
                    
                    # Update analysis metadata
                    if not analysis.analysis_metadata:
                        analysis.analysis_metadata = {"document_title": proper_title}
                    elif isinstance(analysis.analysis_metadata, dict):
                        analysis.analysis_metadata["document_title"] = proper_title
                    
                    session.commit()
                    fixed_count += 1
                    
                    logger.info(f"Fixed: {analysis.document_id} -> '{proper_title}'")
                    
                else:
                    failed_count += 1
                    logger.warning(f"No title found in Pinecone for {analysis.document_id}")
                
            except Exception as e:
                failed_count += 1
                logger.error(f"Failed to fix {analysis.document_id}: {e}")
                session.rollback()
        
        logger.info(f"Retroactive fix completed: {fixed_count} fixed, {failed_count} failed")
        
    except Exception as e:
        logger.error(f"Retroactive fix failed: {e}")
    finally:
        session.close()

if __name__ == "__main__":
    # Set required environment variables
    os.environ['PINECONE_API_KEY'] = 'pcsk_2rHQsP_McM8QHMa8J1uYhGmr2EnTvByZkNTsFSz3oL2MhchnxCsYB4jxJuWaHwZGyaUtwq'
    os.environ['DATABASE_URL'] = 'postgresql://postgres:password@localhost:5432/security_review'
    
    # Run the fix
    asyncio.run(retroactive_title_fix())
