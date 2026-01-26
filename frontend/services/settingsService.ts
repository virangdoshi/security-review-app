// Settings service for managing user preferences

export interface DarkModeSetting {
  darkMode: boolean;
}

const API_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';

export const getDarkMode = async (): Promise<boolean> => {
  try {
    const response = await fetch(`${API_URL}/api/settings/dark-mode`);
    if (response.ok) {
      const data = await response.json();
      return data.dark_mode;
    }
  } catch (error) {
    console.error('Failed to fetch dark mode setting:', error);
  }
  
  // Fallback to localStorage, default to true (dark mode) if not set
  const stored = localStorage.getItem('darkMode');
  return stored === null ? true : stored === 'true';
};

export const setDarkMode = async (darkMode: boolean): Promise<void> => {
  try {
    const response = await fetch(`${API_URL}/api/settings/dark-mode`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({ dark_mode: darkMode }),
    });
    
    if (!response.ok) {
      throw new Error('Failed to save dark mode setting');
    }
  } catch (error) {
    console.error('Failed to save dark mode setting:', error);
  }
  
  // Always save to localStorage as fallback
  localStorage.setItem('darkMode', darkMode.toString());
};
