import React, { useState, useEffect } from 'react';

interface Space {
  key: string;
  name: string;
  type: string;
  description: string;
  status: string;
}

interface ConfluenceSpaceSelectorProps {
  integrationName: string;
  onSpaceSelected: (spaceKey: string) => void;
  onIndexSpace: (spaceKey: string) => void;
  isIndexing?: boolean;
}

const ConfluenceSpaceSelector: React.FC<ConfluenceSpaceSelectorProps> = ({
  integrationName,
  onSpaceSelected,
  onIndexSpace,
  isIndexing = false
}) => {
  const [spaces, setSpaces] = useState<Space[]>([]);
  const [selectedSpace, setSelectedSpace] = useState<string>('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string>('');

  useEffect(() => {
    fetchSpaces();
  }, [integrationName]);

  const fetchSpaces = async () => {
    setLoading(true);
    setError('');
    const apiBase = process.env.NEXT_PUBLIC_API_URL || '';
    try {
      const response = await fetch(`${apiBase}/api/integrations/${integrationName}/spaces`);
      const data = await response.json();
      
      if (response.ok) {
        setSpaces(data.spaces || []);
      } else {
        setError(data.error || 'Failed to fetch spaces');
      }
    } catch (err) {
      setError('Network error while fetching spaces');
    } finally {
      setLoading(false);
    }
  };

  const handleSpaceChange = (spaceKey: string) => {
    setSelectedSpace(spaceKey);
    onSpaceSelected(spaceKey);
  };

  const handleIndexSpace = async () => {
    if (!selectedSpace) return;
    
    onIndexSpace(selectedSpace);
  };

  return (
    <div className="confluence-space-selector p-4 border rounded-lg bg-white">
      <h3 className="text-lg font-semibold mb-4">Select Confluence Space</h3>
      
      {loading && (
        <div className="text-gray-500">Loading available spaces...</div>
      )}
      
      {error && (
        <div className="text-red-500 mb-4 p-2 bg-red-50 rounded">
          Error: {error}
        </div>
      )}
      
      {!loading && !error && (
        <>
          <div className="mb-4">
            <label htmlFor="space-select" className="block text-sm font-medium text-gray-700 mb-2">
              Available Spaces:
            </label>
            <select
              id="space-select"
              value={selectedSpace}
              onChange={(e) => handleSpaceChange(e.target.value)}
              className="w-full p-2 border border-gray-300 rounded-md focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
              disabled={spaces.length === 0}
            >
              <option value="">Select a space...</option>
              {spaces.map((space) => (
                <option key={space.key} value={space.key}>
                  {space.name} ({space.key}) - {space.type}
                </option>
              ))}
            </select>
          </div>
          
          {selectedSpace && (
            <div className="mb-4 p-3 bg-gray-50 rounded">
              <h4 className="font-medium text-gray-900 mb-2">Selected Space Details:</h4>
              <div className="text-sm text-gray-600">
                <p><strong>Name:</strong> {spaces.find(s => s.key === selectedSpace)?.name}</p>
                <p><strong>Key:</strong> {selectedSpace}</p>
                <p><strong>Type:</strong> {spaces.find(s => s.key === selectedSpace)?.type}</p>
                <p><strong>Status:</strong> {spaces.find(s => s.key === selectedSpace)?.status}</p>
                {spaces.find(s => s.key === selectedSpace)?.description && (
                  <p><strong>Description:</strong> {spaces.find(s => s.key === selectedSpace)?.description}</p>
                )}
              </div>
            </div>
          )}
          
          <div className="flex gap-2">
            <button
              onClick={handleIndexSpace}
              disabled={!selectedSpace || isIndexing}
              className="px-4 py-2 bg-blue-600 text-white rounded-md hover:bg-blue-700 disabled:bg-gray-400 disabled:cursor-not-allowed"
            >
              {isIndexing ? 'Indexing...' : 'Index Space'}
            </button>
            
            <button
              onClick={fetchSpaces}
              disabled={loading}
              className="px-4 py-2 bg-gray-600 text-white rounded-md hover:bg-gray-700 disabled:bg-gray-400"
            >
              Refresh Spaces
            </button>
          </div>
        </>
      )}
      
      {spaces.length === 0 && !loading && !error && (
        <div className="text-gray-500">
          No Confluence spaces available. Please check your integration configuration.
        </div>
      )}
    </div>
  );
};

export default ConfluenceSpaceSelector;
