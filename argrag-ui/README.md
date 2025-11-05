# ArgRAG Chat UI

A modern, feature-rich chat interface for the ArgRAG (Argument Retrieval-Augmented Generation) system, built with React and Material-UI.

## Features

### 🎨 Modern UI Design
- **Fresh color scheme** with vibrant greens (#00C896) and purples (#6C63FF)
- **Material-UI components** for a polished, professional look
- **Responsive design** that works on desktop and mobile devices
- **Custom theme** with carefully selected colors and typography

### 💬 Chat Interface
- **Real-time messaging** with user and bot message differentiation
- **Source citations** - view the retrieved documents that informed each answer
- **Auto-scroll** to latest messages
- **Loading indicators** for better UX
- **Error handling** with user-friendly messages

### 📚 Chat History
- **Persistent storage** - all chats saved to browser localStorage
- **Quick access** to previous conversations via sidebar
- **Delete individual chats** or clear all history
- **Timestamp display** with smart formatting (relative for recent, absolute for older)

### ⚙️ Query Settings
- **Customizable retrieval parameters**:
  - `top_k`: Number of results to retrieve (1-20)
  - `score_threshold`: Minimum relevance score (0.0-1.0)
  - `use_mmr`: Enable Maximal Marginal Relevance for diversity
  - `mmr_lambda`: Balance between relevance and diversity
- **Settings persistence** per chat session
- **Reset to defaults** option

### 🛠️ Admin Panel
- **Document statistics** - view indexed documents by type
- **ChromaDB monitoring** - check collection status and counts
- **Manual ingestion** - trigger full document re-indexing
- **Metadata management**:
  - Generate metadata (full or incremental)
  - View corpus summary and topics
- **System health** - monitor the backend status

### 🏗️ Architecture

#### Component Structure (DRY Principles)
```
src/
├── components/
│   ├── ChatMessage.js       # Reusable message display
│   ├── ChatInput.js         # Input field with settings
│   ├── ChatHistory.js       # Sidebar with chat history
│   ├── QuerySettingsDialog.js # Settings modal
│   ├── AdminPanel.js        # Admin functionality drawer
│   └── LoadingIndicator.js # Loading state component
├── services/
│   └── api.js              # Centralized API client
├── utils/
│   └── storage.js          # localStorage abstraction
├── theme.js                # Material-UI theme configuration
└── App.js                  # Main application component
```

#### API Integration
All backend endpoints are supported:
- `/healthz` - Health check
- `/query` - Main query endpoint with full parameter support
- `/ingest/run` - Trigger document ingestion
- `/documents` - List indexed documents
- `/documents/content` - Get document content by path
- `/documents/stats` - Document statistics
- `/chroma/stats` - ChromaDB statistics
- `/metadata/generate` - Generate corpus metadata
- `/metadata/summary` - View metadata summary

### 🔌 Extensibility

The application is designed for easy extension:

1. **Add new API endpoints** - Extend `src/services/api.js`
2. **Create new components** - Follow the existing component pattern
3. **Customize theme** - Modify `src/theme.js`
4. **Add new features** - Use the existing state management patterns

Example: Adding a new API endpoint
```javascript
// In src/services/api.js
export const api = {
  // ... existing methods
  
  newEndpoint: async (params) => {
    const response = await apiClient.post('/new-endpoint', params);
    return response.data;
  },
};
```

## Installation

```bash
cd argrag-ui
npm install
```

## Configuration

Create a `.env` file (or copy `.env.example`):

```bash
REACT_APP_API_URL=http://localhost:8000
```

## Available Scripts

### `npm start`

Runs the app in the development mode.\
Open [http://localhost:3000](http://localhost:3000) to view it in your browser.

The page will reload when you make changes.\
You may also see any lint errors in the console.

### `npm test`

Launches the test runner in the interactive watch mode.\
See the section about [running tests](https://facebook.github.io/create-react-app/docs/running-tests) for more information.

### `npm run build`

Builds the app for production to the `build` folder.\
It correctly bundles React in production mode and optimizes the build for the best performance.

The build is minified and the filenames include the hashes.\
Your app is ready to be deployed!

See the section about [deployment](https://facebook.github.io/create-react-app/docs/deployment) for more information.

## Usage Guide

### Starting a New Chat
1. Type your question in the input field at the bottom
2. Press Enter or click the Send button
3. View the AI's response along with source documents

### Viewing Sources
- Click "View X sources" below any bot message to see retrieved documents
- Each source shows relevance score and content snippet

### Adjusting Query Settings
1. Click the Settings icon (⚙️) next to the input field
2. Adjust parameters:
   - **top_k**: More results = more context but slower
   - **score_threshold**: Higher = stricter relevance filtering
   - **MMR**: Enable for more diverse results
3. Click "Save" to apply

### Managing Chat History
1. Click the Menu icon (☰) in the top left
2. Browse previous conversations
3. Click a chat to reload it
4. Use trash icons to delete individual chats
5. Use "Delete All" to clear entire history

### Admin Functions
1. Click the Admin icon in the top right
2. View system statistics
3. Trigger document ingestion or metadata generation
4. Monitor ChromaDB collections

### Keyboard Shortcuts
- **Enter**: Send message
- **Shift + Enter**: New line in input

## Browser Support

- Chrome/Edge (latest)
- Firefox (latest)
- Safari (latest)

## Local Storage

The app stores chat history in browser localStorage:
- Key: `argrag_chat_history`
- Format: JSON array of chat objects
- Persists across browser sessions
- Can be cleared via the UI or browser settings

## Troubleshooting

### Connection Errors
- Ensure the backend is running on the configured port (default: 8000)
- Check CORS settings on the backend
- Verify `.env` file configuration

### Chat History Not Saving
- Check browser localStorage is enabled
- Ensure you're not in incognito/private mode
- Clear browser cache if issues persist

### Styling Issues
- Clear browser cache
- Check for console errors
- Ensure all Material-UI dependencies are installed

## Contributing

To add new features:
1. Create components in `src/components/`
2. Add API methods to `src/services/api.js`
3. Update the main App.js to integrate
4. Follow the existing code style and patterns

## Dependencies

Main dependencies:
- React 19.2.0
- Material-UI (@mui/material, @mui/icons-material)
- Axios (HTTP client)
- Emotion (CSS-in-JS)

## Learn More

You can learn more in the [Create React App documentation](https://facebook.github.io/create-react-app/docs/getting-started).

To learn React, check out the [React documentation](https://reactjs.org/).

### `npm run eject`

**Note: this is a one-way operation. Once you `eject`, you can't go back!**

If you aren't satisfied with the build tool and configuration choices, you can `eject` at any time. This command will remove the single build dependency from your project.

Instead, it will copy all the configuration files and the transitive dependencies (webpack, Babel, ESLint, etc) right into your project so you have full control over them. All of the commands except `eject` will still work, but they will point to the copied scripts so you can tweak them. At this point you're on your own.

You don't have to ever use `eject`. The curated feature set is suitable for small and middle deployments, and you shouldn't feel obligated to use this feature. However we understand that this tool wouldn't be useful if you couldn't customize it when you are ready for it.

## Learn More

You can learn more in the [Create React App documentation](https://facebook.github.io/create-react-app/docs/getting-started).

To learn React, check out the [React documentation](https://reactjs.org/).

### Code Splitting

This section has moved here: [https://facebook.github.io/create-react-app/docs/code-splitting](https://facebook.github.io/create-react-app/docs/code-splitting)

### Analyzing the Bundle Size

This section has moved here: [https://facebook.github.io/create-react-app/docs/analyzing-the-bundle-size](https://facebook.github.io/create-react-app/docs/analyzing-the-bundle-size)

### Making a Progressive Web App

This section has moved here: [https://facebook.github.io/create-react-app/docs/making-a-progressive-web-app](https://facebook.github.io/create-react-app/docs/making-a-progressive-web-app)

### Advanced Configuration

This section has moved here: [https://facebook.github.io/create-react-app/docs/advanced-configuration](https://facebook.github.io/create-react-app/docs/advanced-configuration)

### Deployment

This section has moved here: [https://facebook.github.io/create-react-app/docs/deployment](https://facebook.github.io/create-react-app/docs/deployment)

### `npm run build` fails to minify

This section has moved here: [https://facebook.github.io/create-react-app/docs/troubleshooting#npm-run-build-fails-to-minify](https://facebook.github.io/create-react-app/docs/troubleshooting#npm-run-build-fails-to-minify)
