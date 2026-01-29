'use client';

import { useEffect } from 'react';
import { useRouter } from 'next/navigation';

export default function ReviewRedirectPage() {
  const router = useRouter();

  useEffect(() => {
    // Redirect to the reviews page (previous reviews)
    router.replace('/reviews');
  }, [router]);

  // Show a loading state while redirecting
  return (
    <div className="min-h-screen flex items-center justify-center bg-gray-50 dark:bg-gray-900">
      <div className="text-center">
        <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-primary-600 mx-auto mb-4"></div>
        <p className="text-gray-600 dark:text-gray-400">Redirecting to reviews...</p>
      </div>
    </div>
  );
}
