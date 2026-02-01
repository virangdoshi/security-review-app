import React, { useState, useCallback, useEffect } from 'react';
import { useRouter } from 'next/navigation';
import { ArrowUpTrayIcon, MagnifyingGlassIcon, ArrowRightIcon } from '@heroicons/react/24/outline';

type FlowMode = 'upload' | 'search';

interface Document {
  id: string;
  title: string;
  content?: string;
  url?: string;
  metadata?: any;
}

interface SimplifiedDocumentFlowProps {
  darkMode?: boolean;
  onDocumentReady?: (document: Document) => void;
  recentDocs?: Document[];
}

export default function SimplifiedDocumentFlow({ 
  darkMode = false, 
  onDocumentReady,
  recentDocs = []
}: SimplifiedDocumentFlowProps) {
  const [mode, setMode] = useState<FlowMode>('upload');
  const [searchQuery, setSearchQuery] = useState('');
  const [searchResults, setSearchResults] = useState<Document[]>([]);
  const [isSearching, setIsSearching] = useState(false);
  const [uploadedFile, setUploadedFile] = useState<File | null>(null);
  const [isUploading, setIsUploading] = useState(false);
  const router = useRouter();

  // Handle file upload
  const handleFileUpload = useCallback(async (file: File) => {
    setUploadedFile(file);
    setIsUploading(true);

    try {
      const formData = new FormData();
      formData.append('file', file);

      const response = await fetch('/api/documents/upload', {
        method: 'POST',
        body: formData,
      });

      if (!response.ok) {
        throw new Error('Upload failed');
      }

      const result = await response.json();
      
      // Create document object
      const document: Document = {
        id: result.document_id,
        title: file.name,
        content: result.content,
        metadata: {
          file_type: file.type,
          file_size: file.size,
          upload_date: new Date().toISOString()
        }
      };

      onDocumentReady?.(document);
    } catch (error) {
      console.error('Upload error:', error);
    } finally {
      setIsUploading(false);
    }
  }, [onDocumentReady]);

  // Handle document search
  const handleSearch = useCallback(async (query: string) => {
    if (!query.trim()) return;

    setIsSearching(true);
    try {
      const response = await fetch(`/api/documents/search?q=${encodeURIComponent(query)}`);
      if (!response.ok) throw new Error('Search failed');
      
      const results = await response.json();
      setSearchResults(results.documents || []);
    } catch (error) {
      console.error('Search error:', error);
      setSearchResults([]);
    } finally {
      setIsSearching(false);
    }
  }, []);

  // Handle document selection
  const handleDocumentSelect = useCallback((document: Document) => {
    onDocumentReady?.(document);
  }, [onDocumentReady]);

  // Handle drag and drop
  const handleDragOver = useCallback((e: React.DragEvent) => {
    e.preventDefault();
  }, []);

  const handleDrop = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    const files = Array.from(e.dataTransfer.files);
    if (files.length > 0) {
      handleFileUpload(files[0]);
    }
  }, [handleFileUpload]);

  return (
    <div className={`max-w-4xl mx-auto p-6 ${darkMode ? 'text-white' : 'text-gray-900'}`}>
      <div className="mb-8">
        <h2 className={`text-2xl font-bold mb-2 ${darkMode ? 'text-white' : 'text-gray-900'}`}>
          Add Document for Review
        </h2>
        <p className={`${darkMode ? 'text-gray-400' : 'text-gray-600'}`}>
          Choose how you'd like to add a document to analyze
        </p>
      </div>

      {/* Mode Selection */}
      <div className="grid grid-cols-2 gap-6 mb-8">
        <button
          onClick={() => setMode('upload')}
          className={`p-6 rounded-lg border-2 border-dashed transition-all hover:scale-105 ${
            mode === 'upload' 
              ? 'border-primary-500 bg-primary-50 dark:bg-primary-900/20' 
              : darkMode 
                ? 'border-gray-600 hover:border-primary-500 bg-gray-700' 
                : 'border-gray-300 hover:border-primary-500 bg-gray-50'
          }`}
        >
          <ArrowUpTrayIcon className={`h-12 w-12 mx-auto mb-4 ${
            mode === 'upload' ? 'text-primary-500' : darkMode ? 'text-primary-400' : 'text-primary-600'
          }`} />
          <h3 className={`font-semibold mb-2 ${darkMode ? 'text-white' : 'text-gray-900'}`}>
            Upload Document
          </h3>
          <p className={`text-sm ${darkMode ? 'text-gray-400' : 'text-gray-600'}`}>
            Upload PDF or Markdown files
          </p>
        </button>

        <button
          onClick={() => setMode('search')}
          className={`p-6 rounded-lg border-2 border-dashed transition-all hover:scale-105 ${
            mode === 'search' 
              ? 'border-primary-500 bg-primary-50 dark:bg-primary-900/20' 
              : darkMode 
                ? 'border-gray-600 hover:border-primary-500 bg-gray-700' 
                : 'border-gray-300 hover:border-primary-500 bg-gray-50'
          }`}
        >
          <MagnifyingGlassIcon className={`h-12 w-12 mx-auto mb-4 ${
            mode === 'search' ? 'text-primary-500' : darkMode ? 'text-primary-400' : 'text-primary-600'
          }`} />
          <h3 className={`font-semibold mb-2 ${darkMode ? 'text-white' : 'text-gray-900'}`}>
            Search Documents
          </h3>
          <p className={`text-sm ${darkMode ? 'text-gray-400' : 'text-gray-600'}`}>
            Search existing document library
          </p>
        </button>
      </div>

      {/* Upload Mode */}
      {mode === 'upload' && (
        <div
          className={`border-2 border-dashed rounded-lg p-8 text-center transition-colors ${
            darkMode 
              ? 'border-gray-600 bg-gray-700 hover:border-primary-500' 
              : 'border-gray-300 bg-gray-50 hover:border-primary-500'
          }`}
          onDragOver={handleDragOver}
          onDrop={handleDrop}
        >
          <ArrowUpTrayIcon className={`h-16 w-16 mx-auto mb-4 ${darkMode ? 'text-gray-400' : 'text-gray-500'}`} />
          <h3 className={`text-lg font-semibold mb-2 ${darkMode ? 'text-white' : 'text-gray-900'}`}>
            {uploadedFile ? uploadedFile.name : 'Drop file here or click to browse'}
          </h3>
          <p className={`text-sm mb-4 ${darkMode ? 'text-gray-400' : 'text-gray-600'}`}>
            PDF and Markdown files supported
          </p>
          <input
            type="file"
            accept=".pdf,.md,.markdown"
            onChange={(e) => e.target.files?.[0] && handleFileUpload(e.target.files[0])}
            className="hidden"
            id="file-upload"
          />
          <label
            htmlFor="file-upload"
            className={`inline-block px-6 py-3 rounded-lg font-medium cursor-pointer transition-colors ${
              darkMode
                ? 'bg-primary-600 text-white hover:bg-primary-700'
                : 'bg-primary-600 text-white hover:bg-primary-700'
            }`}
          >
            {isUploading ? 'Uploading...' : 'Choose File'}
          </label>
        </div>
      )}

      {/* Search Mode */}
      {mode === 'search' && (
        <div>
          <div className="mb-6">
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => {
                setSearchQuery(e.target.value);
                if (e.target.value.trim()) {
                  handleSearch(e.target.value);
                } else {
                  setSearchResults([]);
                }
              }}
              placeholder="Search documents by title, content, or tags..."
              className={`w-full px-4 py-3 rounded-lg border transition-colors ${
                darkMode
                  ? 'bg-gray-700 border-gray-600 text-white placeholder-gray-400'
                  : 'bg-white border-gray-300 text-gray-900 placeholder-gray-500'
              }`}
            />
          </div>

          {isSearching && (
            <div className={`text-center py-8 ${darkMode ? 'text-gray-400' : 'text-gray-600'}`}>
              Searching...
            </div>
          )}

          {searchResults.length > 0 && (
            <div className="space-y-4">
              <h3 className={`font-semibold mb-3 ${darkMode ? 'text-white' : 'text-gray-900'}`}>
                Search Results
              </h3>
              {searchResults.map((doc) => (
                <div
                  key={doc.id}
                  onClick={() => handleDocumentSelect(doc)}
                  className={`p-4 rounded-lg border cursor-pointer transition-all hover:scale-102 ${
                    darkMode
                      ? 'bg-gray-700 border-gray-600 hover:border-primary-500'
                      : 'bg-white border-gray-200 hover:border-primary-500'
                  }`}
                >
                  <h4 className={`font-medium mb-2 ${darkMode ? 'text-white' : 'text-gray-900'}`}>
                    {doc.title}
                  </h4>
                  {doc.content && (
                    <p className={`text-sm line-clamp-2 ${darkMode ? 'text-gray-400' : 'text-gray-600'}`}>
                      {doc.content.substring(0, 200)}...
                    </p>
                  )}
                </div>
              ))}
            </div>
          )}

          {searchQuery && !isSearching && searchResults.length === 0 && (
            <div className={`text-center py-8 ${darkMode ? 'text-gray-400' : 'text-gray-600'}`}>
              No documents found matching "{searchQuery}"
            </div>
          )}
        </div>
      )}

      {/* Recent Documents */}
      {recentDocs.length > 0 && (
        <div className={`mt-6 p-4 rounded-lg ${darkMode ? 'bg-gray-700' : 'bg-gray-100'}`}>
          <h4 className={`font-semibold mb-3 ${darkMode ? 'text-white' : 'text-gray-900'}`}>
            Recent Documents
          </h4>
          <div className="space-y-2">
            {recentDocs.slice(0, 3).map((doc) => (
              <div
                key={doc.id}
                onClick={() => handleDocumentSelect(doc)}
                className={`p-3 rounded cursor-pointer transition-all hover:scale-102 ${
                  darkMode
                    ? 'bg-gray-600 hover:bg-gray-500'
                    : 'bg-white hover:bg-gray-50'
                }`}
              >
                <div className={`text-sm font-medium ${darkMode ? 'text-white' : 'text-gray-900'}`}>
                  {doc.title}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
