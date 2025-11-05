# Component Documentation

## Overview
This document describes all the reusable components in the ArgRAG Chat UI.

---

## ChatMessage

**Location**: `src/components/ChatMessage.js`

**Purpose**: Displays a single message in the chat interface with support for user/bot differentiation and source citations.

### Props
| Prop | Type | Description |
|------|------|-------------|
| message | Object | Message data containing text, results, etc. |
| isUser | Boolean | Whether the message is from the user |

### Message Object Structure
```javascript
{
  text: string,          // Message content
  isUser: boolean,       // User vs bot
  results?: Array<{      // Optional retrieval results
    text: string,
    score: number,
    metadata: object
  }>
}
```

### Usage
```javascript
<ChatMessage 
  message={{ text: "Hello!", isUser: true }} 
  isUser={true} 
/>
```

### Features
- Avatar icons (Person for user, SmartToy for bot)
- Color-coded messages (primary for user, white for bot)
- Expandable source citations
- Score display for retrieved documents
- Metadata chips for document sources

---

## ChatInput

**Location**: `src/components/ChatInput.js`

**Purpose**: Input field for user queries with settings access.

### Props
| Prop | Type | Description |
|------|------|-------------|
| onSend | Function | Callback when message is sent (text) => void |
| onSettingsClick | Function | Callback when settings icon clicked |
| loading | Boolean | Whether a query is in progress |

### Usage
```javascript
<ChatInput 
  onSend={(text) => handleSend(text)}
  onSettingsClick={() => setSettingsOpen(true)}
  loading={false}
/>
```

### Features
- Multi-line text input (max 4 rows)
- Send button (disabled when empty or loading)
- Settings button for query configuration
- Enter to send, Shift+Enter for new line
- Auto-focus on mount

---

## ChatHistory

**Location**: `src/components/ChatHistory.js`

**Purpose**: Sidebar drawer displaying chat history with management options.

### Props
| Prop | Type | Description |
|------|------|-------------|
| open | Boolean | Whether drawer is open |
| onClose | Function | Callback to close drawer |
| chats | Array | Array of chat objects |
| onSelectChat | Function | Callback when chat selected (chat) => void |
| onDeleteChat | Function | Callback to delete chat (chatId) => void |
| onDeleteAll | Function | Callback to delete all chats |

### Chat Object Structure
```javascript
{
  id: number,           // Unique identifier
  query: string,        // User's question
  answer: string,       // Bot's response
  results: Array,       // Retrieval results
  timestamp: string,    // ISO date string
  settings: Object      // Query settings used
}
```

### Usage
```javascript
<ChatHistory
  open={historyOpen}
  onClose={() => setHistoryOpen(false)}
  chats={chatHistory}
  onSelectChat={handleSelectChat}
  onDeleteChat={handleDeleteChat}
  onDeleteAll={handleDeleteAllChats}
/>
```

### Features
- Smart timestamp formatting (relative/absolute)
- Individual chat deletion
- Bulk delete with confirmation
- Empty state message
- Truncated query preview

---

## QuerySettingsDialog

**Location**: `src/components/QuerySettingsDialog.js`

**Purpose**: Modal dialog for configuring query parameters.

### Props
| Prop | Type | Description |
|------|------|-------------|
| open | Boolean | Whether dialog is open |
| onClose | Function | Callback to close dialog |
| settings | Object | Current settings object |
| onSave | Function | Callback with new settings (settings) => void |

### Settings Object Structure
```javascript
{
  top_k: number,           // Number of results (1-20)
  score_threshold: number, // Min score (0.0-1.0)
  use_mmr: boolean,        // Enable MMR
  mmr_lambda: number       // MMR parameter (0.0-1.0)
}
```

### Usage
```javascript
<QuerySettingsDialog
  open={settingsOpen}
  onClose={() => setSettingsOpen(false)}
  settings={querySettings}
  onSave={(settings) => setQuerySettings(settings)}
/>
```

### Features
- Slider + text field for each parameter
- Visual parameter descriptions
- Reset to defaults button
- MMR settings only shown when enabled
- Real-time preview of values

---

## AdminPanel

**Location**: `src/components/AdminPanel.js`

**Purpose**: Right-side drawer with admin functionality and system monitoring.

### Props
| Prop | Type | Description |
|------|------|-------------|
| open | Boolean | Whether drawer is open |
| onClose | Function | Callback to close drawer |

### Usage
```javascript
<AdminPanel 
  open={adminOpen} 
  onClose={() => setAdminOpen(false)} 
/>
```

### Features
- Document statistics by type
- ChromaDB collection monitoring
- Manual ingestion trigger
- Metadata generation (full/incremental)
- Metadata summary viewer
- Recent documents list
- Error/success notifications
- Auto-refresh data on open

### API Calls
- `getDocumentStats()` - Document counts
- `getChromaStats()` - Collection info
- `getMetadataSummary()` - Corpus metadata
- `listDocuments()` - Document listing
- `triggerFullIngest()` - Start ingestion
- `generateMetadata(incremental)` - Create metadata

---

## LoadingIndicator

**Location**: `src/components/LoadingIndicator.js`

**Purpose**: Reusable loading state component.

### Props
| Prop | Type | Description |
|------|------|-------------|
| message | String | Loading message (default: "Loading...") |

### Usage
```javascript
<LoadingIndicator message="Thinking..." />
```

### Features
- Circular progress spinner
- Customizable message
- Centered layout
- Consistent styling

---

## Styling Patterns

### Theme Access
```javascript
import { useTheme } from '@mui/material/styles';

const theme = useTheme();
// Access: theme.palette.primary.main
```

### Common SX Props
```javascript
// Primary button color
sx={{ 
  bgcolor: 'primary.main',
  '&:hover': { bgcolor: 'primary.dark' }
}}

// Card elevation
sx={{ 
  elevation: 1,
  borderRadius: 2
}}

// Responsive spacing
sx={{ 
  p: 2,      // padding: 16px
  my: 3,     // margin vertical: 24px
  gap: 1     // gap: 8px
}}
```

---

## Component Patterns

### State Management
```javascript
// Local state
const [value, setValue] = useState(initialValue);

// Derived state
const isEmpty = messages.length === 0;

// Effects
useEffect(() => {
  // Run on mount or when dependencies change
}, [dependency]);
```

### Error Handling
```javascript
try {
  const data = await api.someCall();
  // Process data
} catch (err) {
  setError(err.message);
} finally {
  setLoading(false);
}
```

### Event Handlers
```javascript
const handleAction = async (param) => {
  setLoading(true);
  try {
    await performAction(param);
  } catch (err) {
    console.error(err);
  } finally {
    setLoading(false);
  }
};
```

---

## Creating New Components

### Template
```javascript
import React, { useState } from 'react';
import { Box, Typography } from '@mui/material';

const NewComponent = ({ prop1, prop2 }) => {
  const [state, setState] = useState(null);
  
  const handleAction = () => {
    // Handle user action
  };
  
  return (
    <Box sx={{ p: 2 }}>
      <Typography variant="h6">
        {prop1}
      </Typography>
      {/* Component content */}
    </Box>
  );
};

export default NewComponent;
```

### Best Practices
1. **Single Responsibility**: Each component has one purpose
2. **Props Interface**: Clear, typed props
3. **Error Boundaries**: Handle errors gracefully
4. **Accessibility**: Use semantic HTML and ARIA labels
5. **Performance**: Use React.memo for expensive renders
6. **Styling**: Use MUI sx prop for consistency

### File Organization
```
src/components/
├── ComponentName.js      # Component code
└── ComponentName.test.js # Unit tests (optional)
```

---

## Testing Components

### Test Template
```javascript
import { render, screen, fireEvent } from '@testing-library/react';
import ChatInput from './ChatInput';

test('calls onSend when send button clicked', () => {
  const handleSend = jest.fn();
  render(<ChatInput onSend={handleSend} />);
  
  const input = screen.getByPlaceholderText('Ask a question...');
  fireEvent.change(input, { target: { value: 'Test' } });
  
  const button = screen.getByRole('button');
  fireEvent.click(button);
  
  expect(handleSend).toHaveBeenCalledWith('Test');
});
```

---

## Extending Components

### Adding a New Feature to ChatMessage
```javascript
// 1. Add prop
const ChatMessage = ({ message, isUser, showTimestamp = false }) => {
  
  // 2. Implement feature
  const formatTime = (timestamp) => {
    return new Date(timestamp).toLocaleTimeString();
  };
  
  // 3. Render conditionally
  return (
    <Box>
      {showTimestamp && (
        <Typography variant="caption">
          {formatTime(message.timestamp)}
        </Typography>
      )}
      {/* Existing content */}
    </Box>
  );
};
```

### Creating a Variant
```javascript
// Create ChatMessageCompact.js
const ChatMessageCompact = ({ message, isUser }) => {
  return (
    <Box sx={{ py: 1 }}>
      <Typography variant="body2">{message.text}</Typography>
    </Box>
  );
};
```

---

## Common Issues

### Component Not Re-rendering
- Check if props are actually changing
- Verify state updates use setState, not direct mutation
- Ensure dependencies in useEffect are correct

### Style Not Applying
- Check sx prop syntax
- Verify theme is available (wrapped in ThemeProvider)
- Inspect element in DevTools

### Event Handler Not Firing
- Verify handler is passed as prop
- Check if button is disabled
- Look for preventDefault() blocking events

---

## Resources

- [Material-UI Documentation](https://mui.com/material-ui/getting-started/)
- [React Hooks API](https://react.dev/reference/react)
- [Testing Library](https://testing-library.com/docs/react-testing-library/intro/)
