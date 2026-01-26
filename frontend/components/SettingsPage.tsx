'use client';

import { useState, useEffect } from 'react';
import { Shield, CheckCircle, XCircle, AlertCircle, Loader2 } from 'lucide-react';
import { useDarkMode } from '@/contexts/DarkModeContext';
import { formatToLocalDateTime } from '../lib/dateUtils';

interface LLMProvider {
  provider: string;
  name: string;
  available: boolean;
  status: string;
  model?: string;
  error?: string;
}

interface ProvidersResponse {
  providers: LLMProvider[];
  current_provider: string;
  timestamp: string;
}

interface SettingResponse {
  provider: string;
  status: string;
  timestamp: string;
}

interface SettingsPageProps {
  // No props needed - using context instead
}

export default function SettingsPage({}: SettingsPageProps = {}) {
  const { darkMode } = useDarkMode()
  const [providers, setProviders] = useState<ProvidersResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [updating, setUpdating] = useState(false);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);

  useEffect(() => {
    fetchProviders();
  }, []);

  const fetchProviders = async () => {
    try {
      setLoading(true);
      setError(null);
      const response = await fetch('/api/settings/settings/providers');
      const data = await response.json();
      setProviders(data);
    } catch (err) {
      setError('Failed to fetch provider status');
      console.error('Error fetching providers:', err);
    } finally {
      setLoading(false);
    }
  };

  const handleProviderChange = async (provider: string) => {
    if (!providers?.providers.find(p => p.provider === provider && p.available)) {
      return;
    }

    try {
      setUpdating(true);
      setSuccessMessage(null);
      
      const response = await fetch('/api/settings/settings/provider', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({ provider }),
      });

      if (!response.ok) {
        const errorData = await response.json();
        throw new Error(errorData.detail || 'Failed to update provider');
      }

      const result: SettingResponse = await response.json();
      setSuccessMessage(`Successfully switched to ${result.provider}`);
      
      // Refresh providers status
      await fetchProviders();
      
      // Clear success message after 3 seconds
      setTimeout(() => setSuccessMessage(null), 3000);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to update provider');
      console.error('Error updating provider:', err);
    } finally {
      setUpdating(false);
    }
  };

  const getProviderIcon = (provider: string) => {
    switch (provider) {
      case 'openai':
        return '🤖';
      case 'anthropic':
        return '🧠';
      case 'gemini':
        return '💎';
      default:
        return '🔧';
    }
  };

  const getStatusIcon = (provider: LLMProvider) => {
    if (!provider.available) {
      return <XCircle className="w-5 h-5 text-red-500" />;
    }
    return <CheckCircle className="w-5 h-5 text-green-500" />;
  };

  const getStatusColor = (provider: LLMProvider) => {
    if (!provider.available) {
      return 'border-red-200 bg-red-50';
    }
    return 'border-green-200 bg-green-50';
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center py-12">
        <Loader2 className="w-8 h-8 animate-spin text-blue-600 mx-auto mb-4" />
        <p className={`${darkMode ? 'text-gray-400' : 'text-gray-600'}`}>Loading settings...</p>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Success Message */}
      {successMessage && (
        <div className={`p-4 rounded-lg border ${
          darkMode 
            ? 'bg-green-900/20 border-green-800 text-green-200' 
            : 'bg-green-50 border-green-200 text-green-800'
        }`}>
          <div className="flex items-center gap-2">
            <CheckCircle className="w-5 h-5 text-green-600 dark:text-green-400" />
            <p>{successMessage}</p>
          </div>
        </div>
      )}

      {/* Error Message */}
      {error && (
        <div className={`p-4 rounded-lg border ${
          darkMode 
            ? 'bg-red-900/20 border-red-800 text-red-200' 
            : 'bg-red-50 border-red-200 text-red-800'
        }`}>
          <div className="flex items-center gap-2">
            <AlertCircle className="w-5 h-5 text-red-600 dark:text-red-400" />
            <p>{error}</p>
          </div>
        </div>
      )}

      {/* Dark Mode Setting */}
      <div className={`p-6 rounded-lg border ${
        darkMode ? 'bg-gray-800 border-gray-700' : 'bg-white border-gray-200'
      }`}>
        <h3 className={`text-lg font-semibold mb-4 ${darkMode ? 'text-white' : 'text-gray-900'}`}>
          Appearance
        </h3>
        
        <div className="flex items-center justify-between">
          <div>
            <h4 className={`text-sm font-medium ${darkMode ? 'text-white' : 'text-gray-900'}`}>Dark Mode</h4>
            <p className={`text-sm ${darkMode ? 'text-gray-400' : 'text-gray-500'}`}>Toggle dark mode theme for the application</p>
          </div>
          <label className="flex items-center cursor-pointer">
            <input
              type="checkbox"
              checked={darkMode}
              onChange={(e) => {
                // This will be handled by the context when the user clicks the toggle in the header
                // The checkbox is now read-only since dark mode is controlled globally
              }}
              className="h-5 w-5 text-primary-600 focus:ring-primary-500 border-gray-300 rounded"
              readOnly
            />
          </label>
        </div>
      </div>

      {/* LLM Provider Selection */}
      <div className={`p-6 rounded-lg border ${
        darkMode ? 'bg-gray-800 border-gray-700' : 'bg-white border-gray-200'
      }`}>
        <h3 className={`text-lg font-semibold mb-4 ${darkMode ? 'text-white' : 'text-gray-900'}`}>
          LLM Provider Selection
        </h3>
        
        <div className="mb-4">
          <p className={`text-sm ${darkMode ? 'text-gray-400' : 'text-gray-600'} mb-4`}>
            Choose your preferred LLM provider for security analysis. Only providers with active connections are available. Unavailable providers are grayed out.
          </p>
          
          {providers && providers.providers && (
            <div className={`text-sm ${darkMode ? 'text-gray-500' : 'text-gray-500'}`}>
              Current provider: <span className={`font-medium ${darkMode ? 'text-white' : 'text-gray-900'}`}>
                {providers.providers.find(p => p.provider === providers.current_provider)?.name || providers.current_provider}
              </span>
            </div>
          )}
        </div>

        <div className="space-y-3">
          {providers?.providers?.map((provider) => (
            <div
              key={provider.provider}
              className={`relative p-4 rounded-lg border-2 transition-all ${
                provider.available
                  ? getStatusColor(provider)
                  : 'border-gray-200 dark:border-gray-700 bg-gray-50 dark:bg-gray-900 opacity-60 cursor-not-allowed'
              } ${
                provider.available && providers.current_provider !== provider.provider
                  ? 'hover:border-blue-300 hover:bg-blue-50 dark:hover:bg-blue-900/20 cursor-pointer'
                  : ''
              } ${
                providers.current_provider === provider.provider
                  ? 'ring-2 ring-blue-500 ring-offset-2'
                  : ''
              }`}
              onClick={() => provider.available && handleProviderChange(provider.provider)}
            >
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-3">
                  <span className="text-2xl">{getProviderIcon(provider.provider)}</span>
                  <div>
                    <h4 className={`font-medium ${darkMode ? 'text-white' : 'text-gray-900'}`}>
                      {provider.name}
                    </h4>
                    <p className={`text-sm ${darkMode ? 'text-gray-400' : 'text-gray-600'}`}>
                      {provider.model && `Model: ${provider.model}`}
                    </p>
                  </div>
                </div>
                
                <div className="flex items-center gap-2">
                  {getStatusIcon(provider)}
                  <span className={`text-sm font-medium ${
                    provider.available
                      ? 'text-green-700 dark:text-green-300'
                      : 'text-red-700 dark:text-red-300'
                  }`}>
                    {provider.status}
                  </span>
                </div>
              </div>
              
              {!provider.available && provider.error && (
                <div className={`mt-2 text-sm ${darkMode ? 'text-red-400' : 'text-red-600'}`}>
                  {provider.error}
                </div>
              )}
              
              {providers.current_provider === provider.provider && (
                <div className="absolute top-2 right-2">
                  <span className="inline-flex items-center px-2 py-1 rounded-full text-xs font-medium bg-blue-100 text-blue-800 dark:bg-blue-900 dark:text-blue-200">
                    Current
                  </span>
                </div>
              )}
            </div>
          ))}
        </div>
      </div>

      {/* Provider Information */}
      <div className={`p-6 rounded-lg border ${
        darkMode ? 'bg-gray-800 border-gray-700' : 'bg-white border-gray-200'
      }`}>
        <h3 className={`text-lg font-semibold mb-4 ${darkMode ? 'text-white' : 'text-gray-900'}`}>
          Provider Information
        </h3>
        
        <div className="space-y-4">
          <div className={`p-4 rounded-lg border ${
            darkMode 
              ? 'bg-blue-900/20 border-blue-800 text-blue-200' 
              : 'bg-blue-50 border-blue-200 text-blue-800'
          }`}>
            <h3 className="font-medium text-blue-900 dark:text-blue-100 mb-2">
              💡 About LLM Providers
            </h3>
            <p className="text-sm text-blue-800 dark:text-blue-200">
              Different LLM providers offer varying capabilities and performance characteristics. 
              Choose the one that best fits your needs and ensure you have valid API keys configured.
            </p>
          </div>
          
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            {providers?.providers.map((provider) => (
              <div
                key={provider.provider}
                className={`p-4 rounded-lg border ${
                  provider.available
                    ? 'border-gray-200 dark:border-gray-700'
                    : 'border-gray-100 dark:border-gray-800 opacity-60'
                }`}
              >
                <div className="flex items-center gap-2 mb-2">
                  <span className="text-xl">{getProviderIcon(provider.provider)}</span>
                  <h4 className={`font-medium ${
                    provider.available 
                      ? (darkMode ? 'text-white' : 'text-gray-900')
                      : (darkMode ? 'text-gray-500' : 'text-gray-400')
                  }`}>
                    {provider.name}
                  </h4>
                </div>
                <div className={`text-sm ${
                  provider.available 
                    ? (darkMode ? 'text-gray-400' : 'text-gray-600')
                    : (darkMode ? 'text-gray-500' : 'text-gray-500')
                }`}>
                  {provider.available ? (
                    <>
                      <p>✅ Available</p>
                      {provider.model && <p>Model: {provider.model}</p>}
                    </>
                  ) : (
                    <p>❌ Not configured</p>
                  )}
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Last Updated */}
      {providers && (
        <div className={`text-center text-sm ${darkMode ? 'text-gray-500' : 'text-gray-400'}`}>
          Last updated: {formatToLocalDateTime(providers.timestamp)}
        </div>
      )}
    </div>
  );
}
