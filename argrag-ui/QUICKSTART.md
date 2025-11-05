# Quick Start Guide - ArgRAG Chat UI

## Prerequisites
- Node.js (v16 or higher)
- npm (v7 or higher)
- ArgRAG backend running on port 8000

## Installation Steps

1. **Navigate to the UI directory**
   ```bash
   cd argrag/argrag-ui
   ```

2. **Install dependencies**
   ```bash
   npm install
   ```

3. **Configure the API URL**
   
   Create a `.env` file in the `argrag-ui` directory:
   ```bash
   REACT_APP_API_URL=http://localhost:8000
   ```
   
   Or copy the example:
   ```bash
   cp .env.example .env
   ```

4. **Start the development server**
   ```bash
   npm start
   ```
   
   The app will open automatically at http://localhost:3000

## First Steps

### 1. Test the Connection
- The app should load without errors
- Open the Admin Panel (gear icon in top right)
- Click "Refresh" to check backend connectivity

### 2. Ask Your First Question
- Type a question in the input field
- Press Enter or click Send
- View the response and source documents

### 3. Explore Features

**Query Settings** (⚙️ icon next to input):
- Adjust `top_k` to change number of results
- Enable MMR for more diverse answers

**Chat History** (☰ menu icon):
- View all past conversations
- Click to reload a chat
- Delete individual or all chats

**Admin Panel** (admin icon):
- View document statistics
- Trigger document ingestion
- Generate metadata
- Monitor ChromaDB

## Common Issues

### Port Already in Use
If port 3000 is busy:
```bash
PORT=3001 npm start
```

### Backend Connection Failed
1. Ensure backend is running: `curl http://localhost:8000/healthz`
2. Check `.env` file has correct API_URL
3. Verify CORS is enabled on backend

### Modules Not Found
```bash
rm -rf node_modules package-lock.json
npm install
```

## Production Build

To create a production build:
```bash
npm run build
```

Serve the build:
```bash
npx serve -s build
```

## Development Tips

### Hot Reload
- Changes to files automatically reload the page
- Component changes update without full reload (Fast Refresh)

### Console Debugging
- Open browser DevTools (F12)
- Check Console tab for errors
- Use Network tab to monitor API calls

### Component Development
- Components are in `src/components/`
- Each is self-contained and reusable
- Follow the existing patterns for new components

## File Structure
```
argrag-ui/
├── public/              # Static files
├── src/
│   ├── components/      # Reusable UI components
│   ├── services/        # API client
│   ├── utils/           # Utilities (localStorage, etc.)
│   ├── theme.js         # Material-UI theme
│   ├── App.js           # Main application
│   └── index.js         # Entry point
├── .env                 # Environment configuration
└── package.json         # Dependencies
```

## Next Steps

1. **Customize the theme** in `src/theme.js`
2. **Add new endpoints** in `src/services/api.js`
3. **Create custom components** in `src/components/`
4. **Extend the Admin Panel** with more features

## Support

For issues or questions:
1. Check the main README.md
2. Review browser console for errors
3. Verify backend logs
4. Check network requests in DevTools

Happy chatting! 🚀
