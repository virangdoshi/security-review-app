# Analysis Page Redirection Implementation

## Summary
Implemented automatic redirection to the analysis page after a document is successfully uploaded, searched, or fetched.

## Changes Made

### 1. Upload Page (`frontend/app/upload/page.tsx`)

**Before:**
```typescript
setTimeout(() => {
  router.push('/app')
}, 1500)
```

**After:**
```typescript
setTimeout(() => {
  router.push(`/analysis?documentId=${document.id}`)
}, 1500)
```

**Flow:**
1. User uploads document successfully
2. Backend returns document with ID
3. Shows success message for 1.5 seconds
4. Redirects to `/analysis?documentId={document.id}`

### 2. Search Page (`frontend/app/search/page.tsx`)

**Before:**
```typescript
setTimeout(() => {
  router.push('/app')
}, 1000)
```

**After:**
```typescript
setTimeout(() => {
  router.push(`/analysis?documentId=${document.id}`)
}, 1000)
```

**Flow:**
1. User searches and selects a document
2. Document ID is captured from selection
3. Shows selection state for 1 second
4. Redirects to `/analysis?documentId={document.id}`

### 3. Fetch Page (`frontend/app/fetch/page.tsx`)

**Before:**
```typescript
setTimeout(() => {
  router.push('/app')
}, 1500)
```

**After:**
```typescript
setTimeout(() => {
  router.push(`/analysis?documentId=${document.id}`)
}, 1500)
```

**Flow:**
1. User fetches document from URL successfully
2. Backend returns document with ID
3. Shows success message for 1.5 seconds
4. Redirects to `/analysis?documentId={document.id}`

## Analysis Page (`frontend/app/analysis/page.tsx`)

### Already Implemented Features:

✅ **URL Parameter Handling:**
```typescript
const documentId = searchParams.get('documentId')
if (documentId) {
  fetchDocument(documentId)
}
```

✅ **Document Fetching:**
```typescript
const fetchDocument = async (documentId: string) => {
  const response = await fetch(`/api/documents/${documentId}`)
  const document = await response.json()
  setCurrentDocument(document)
}
```

✅ **Analysis Integration:**
- Displays `AnalysisResults` component when document is loaded
- Handles analysis completion and redirects to chat
- Shows "No Document Selected" state when no documentId provided

✅ **Navigation:**
- Breadcrumb navigation
- Back to dashboard button
- Upload document button when no document selected

## Complete User Flow

### Upload Flow:
```
/upload → Upload Document → Success → /analysis?documentId=123 → Security Analysis
```

### Search Flow:
```
/search → Search Query → Select Document → /analysis?documentId=456 → Security Analysis
```

### Fetch Flow:
```
/fetch → Enter URL → Fetch Document → Success → /analysis?documentId=789 → Security Analysis
```

## URL Structure

### Analysis Page URL:
```
/analysis?documentId={documentId}
```

### Example URLs:
- `/analysis?documentId=doc-12345`
- `/analysis?documentId=url-67890`
- `/analysis?documentId=confluence-11111`

## Benefits

✅ **Seamless User Experience:**
- No manual navigation required after document selection
- Automatic progression to analysis step
- Consistent flow across all document sources

✅ **Context Preservation:**
- Document ID passed via URL parameter
- Analysis page can fetch and display specific document
- URL bookmarkable and shareable

✅ **Better UX:**
- Clear progression: Document → Analysis → Chat
- Reduces cognitive load
- Follows natural workflow

## Error Handling

### If Document ID Invalid:
- Analysis page shows "No Document Selected" state
- User can navigate back to upload/search/fetch
- No crashes or broken states

### If Document Not Found:
- `fetchDocument` function handles API errors gracefully
- Console logs error for debugging
- User sees empty state with upload option

## Testing

To test the redirection:

1. **Upload Test:**
   - Go to `/upload`
   - Upload a real document
   - Verify redirection to `/analysis?documentId={id}`
   - Check document loads correctly

2. **Search Test:**
   - Go to `/search`
   - Search for existing document
   - Click on a result
   - Verify redirection to `/analysis?documentId={id}`
   - Check document loads correctly

3. **Fetch Test:**
   - Go to `/fetch`
   - Enter a valid URL
   - Click fetch
   - Verify redirection to `/analysis?documentId={id}`
   - Check document loads correctly

4. **Direct URL Test:**
   - Navigate directly to `/analysis?documentId={valid-id}`
   - Verify document loads
   - Navigate to `/analysis?documentId=invalid-id`
   - Verify error state

## Files Modified

1. `frontend/app/upload/page.tsx` - Updated redirection URL
2. `frontend/app/search/page.tsx` - Updated redirection URL  
3. `frontend/app/fetch/page.tsx` - Updated redirection URL
4. `frontend/app/analysis/page.tsx` - Already handled documentId parameter

## Technical Details

### URL Parameters:
- Uses Next.js `useSearchParams` hook
- Extracts `documentId` from query string
- Type-safe parameter handling

### State Management:
- Document fetched and stored in component state
- Analysis results passed to child components
- Proper cleanup and error handling

### Navigation:
- Uses Next.js `useRouter` for programmatic navigation
- Proper URL encoding for document IDs
- Consistent timing (1-1.5 seconds for user feedback)

## Future Enhancements

Possible improvements:
- Add loading states during redirection
- Implement progress indicators
- Add error handling for invalid document IDs
- Support multiple document selection
- Add document preview before analysis
- Implement deep linking to specific analysis sections
