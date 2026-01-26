'use client';

import React, { useState, useEffect } from 'react';
import { useRouter } from 'next/navigation';
import SimplifiedDocumentFlow from '@/components/SimplifiedDocumentFlow';
import { useDarkMode } from '@/contexts/DarkModeContext';

export default function ReviewPage() {
  const router = useRouter();
  const { darkMode } = useDarkMode();
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [document, setDocument] = useState<any>(null);

  useEffect(() => {
    // Check if we have a document in the query params
    const urlParams = new URLSearchParams(window.location.search);
    const docId = urlParams.get('doc');
    
    if (docId && docId !== 'undefined' && docId !== 'null') {
      // Load existing document
      loadDocument(docId);
    } else {
      setLoading(false);
    }
  }, []);

  const loadDocument = async (docId: string) => {
    if (!docId || docId === 'undefined' || docId === 'null') {
      console.warn('Invalid document ID provided, skipping load')
      setError('Invalid document ID')
      setLoading(false)
      return
    }
    
    try {
      const response = await fetch(`/api/documents/${docId}`);
      if (!response.ok) {
        throw new Error('Document not found');
      }
      const doc = await response.json();
      setDocument(doc);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load document');
    } finally {
      setLoading(false);
    }
  };

  const handleDocumentReady = async (doc: any) => {
    setDocument(doc);
    
    // Trigger analysis
    try {
      const response = await fetch('/api/analysis/analyze', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          document_id: doc.id,
          title: doc.title,
          content: doc.content,
        }),
      });

      if (!response.ok) {
        throw new Error('Analysis failed');
      }

      const result = await response.json();
      
      // Redirect to results page
      router.push(`/analysis/results?id=${result.analysis_id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Analysis failed');
    }
  };

  if (loading) {
    return (
      <div className={`min-h-screen flex items-center justify-center ${darkMode ? 'bg-gray-900 text-white' : 'bg-gray-50 text-gray-900'}`}>
        <div className="text-center">
          <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-primary-600 mx-auto mb-4"></div>
          <p>Loading...</p>
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className={`min-h-screen flex items-center justify-center ${darkMode ? 'bg-gray-900 text-white' : 'bg-gray-50 text-gray-900'}`}>
        <div className="text-center">
          <div className={`rounded-lg p-8 ${darkMode ? 'bg-gray-800' : 'bg-white'} shadow-lg`}>
            <h2 className="text-xl font-semibold text-red-600 mb-4">Error</h2>
            <p className={`${darkMode ? 'text-gray-300' : 'text-gray-600'} mb-6`}>{error}</p>
            <button
              onClick={() => router.push('/')}
              className={`px-4 py-2 rounded-lg font-medium transition-colors ${
                darkMode
                  ? 'bg-gray-700 text-gray-300 hover:bg-gray-600'
                  : 'bg-gray-200 text-gray-700 hover:bg-gray-300'
              }`}
            >
              Back to Dashboard
            </button>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className={`min-h-screen ${darkMode ? 'bg-gray-900 text-white' : 'bg-gray-50 text-gray-900'}`}>
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
        {/* Header */}
        <div className="mb-8 flex justify-between items-center">
          <button
            onClick={() => router.push('/')}
            className={`inline-flex items-center px-4 py-2 text-sm font-medium rounded-lg border transition-all duration-200 ${
              darkMode 
                ? 'bg-gray-800 border-gray-700 text-gray-300 hover:bg-gray-700' 
                : 'bg-white border-gray-300 text-gray-700 hover:bg-gray-50'
            }`}
          >
            ← Back to Dashboard
          </button>
          <h1 className="text-3xl font-bold">Document Review</h1>
          <div></div>
        </div>

        {/* Document Flow */}
        <SimplifiedDocumentFlow 
          darkMode={darkMode}
          onDocumentReady={handleDocumentReady}
        />
      </div>
    </div>
  );
}
