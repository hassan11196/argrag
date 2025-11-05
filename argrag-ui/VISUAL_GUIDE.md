# ArgRAG Chat UI - Visual Guide

## Application Layout

```
┌─────────────────────────────────────────────────────────────┐
│ ☰  🧠 ArgRAG Chat                           ➕  ⚙️         │  ← AppBar
├─────────────────────────────────────────────────────────────┤
│                                                             │
│                                                             │
│  ┌───────────────────────────────────────────────────┐    │
│  │ 👤 User Message                                    │    │
│  │    Hello, what is the greenhouse project?         │    │
│  └───────────────────────────────────────────────────┘    │
│                                                             │
│  ┌───────────────────────────────────────────────────┐    │
│  │ 🤖 Bot Message                                     │    │
│  │    The greenhouse project is an initiative...     │    │
│  │    ▼ View 3 sources                               │    │
│  └───────────────────────────────────────────────────┘    │
│                                                             │
│  ┌───────────────────────────────────────────────────┐    │
│  │ 👤 User Message                                    │    │
│  │    Tell me more about the budget                  │    │
│  └───────────────────────────────────────────────────┘    │
│                                                             │
│  ┌───────────────────────────────────────────────────┐    │
│  │ 🤖 Bot Message                                     │    │
│  │    The budget for the project is...               │    │
│  │    ▼ View 5 sources                               │    │
│  └───────────────────────────────────────────────────┘    │
│                                                             │
├─────────────────────────────────────────────────────────────┤
│  ┌────────────────────────────────────────────┐           │
│  │ ⚙️  [  Ask a question...               ] 📤  │           │
│  └────────────────────────────────────────────┘           │
└─────────────────────────────────────────────────────────────┘
                                                    ➕ (FAB)
```

## Component Hierarchy

```
App
├── ThemeProvider (Material-UI Theme)
│   └── CssBaseline
│       ├── AppBar
│       │   └── Toolbar
│       │       ├── IconButton (Menu - opens ChatHistory)
│       │       ├── Psychology Icon
│       │       ├── Typography (Title)
│       │       ├── IconButton (New Chat)
│       │       └── IconButton (Admin - opens AdminPanel)
│       │
│       ├── Container (Main Chat Area)
│       │   ├── Empty State (when no messages)
│       │   │   ├── Psychology Icon
│       │   │   ├── Welcome Typography
│       │   │   └── Description Typography
│       │   │
│       │   └── Messages List (when has messages)
│       │       ├── ChatMessage (User)
│       │       ├── ChatMessage (Bot with sources)
│       │       ├── ChatMessage (User)
│       │       ├── ChatMessage (Bot with sources)
│       │       ├── LoadingIndicator (when loading)
│       │       └── Scroll Anchor
│       │
│       ├── Container (Input Area)
│       │   └── ChatInput
│       │       ├── IconButton (Settings)
│       │       ├── TextField (Multi-line)
│       │       └── IconButton (Send)
│       │
│       ├── ChatHistory (Drawer - left side)
│       │   ├── Header
│       │   │   ├── Typography (Title)
│       │   │   └── IconButton (Delete All)
│       │   └── List
│       │       └── ListItem (for each chat)
│       │           ├── ListItemButton
│       │           │   └── ListItemText
│       │           └── IconButton (Delete)
│       │
│       ├── AdminPanel (Drawer - right side)
│       │   ├── Header
│       │   │   ├── Typography (Title)
│       │   │   └── Button (Refresh)
│       │   ├── Actions Section
│       │   │   ├── Button (Trigger Ingestion)
│       │   │   ├── Button (Generate Metadata Full)
│       │   │   └── Button (Generate Metadata Incremental)
│       │   ├── Accordion (Document Stats)
│       │   ├── Accordion (ChromaDB Stats)
│       │   ├── Accordion (Metadata Summary)
│       │   └── Accordion (Recent Documents)
│       │
│       ├── QuerySettingsDialog (Modal)
│       │   ├── DialogTitle
│       │   ├── DialogContent
│       │   │   ├── Slider + TextField (top_k)
│       │   │   ├── Slider + TextField (score_threshold)
│       │   │   ├── Switch (use_mmr)
│       │   │   └── Slider + TextField (mmr_lambda)
│       │   └── DialogActions
│       │       ├── Button (Reset)
│       │       ├── Button (Cancel)
│       │       └── Button (Save)
│       │
│       ├── Snackbar (Error notifications)
│       │   └── Alert
│       │
│       └── Fab (Floating Action Button - New Chat)
```

## Color Scheme

### Primary Colors
```
Primary Green:   #00C896  ████  Fresh, modern, eco-friendly
Primary Light:   #4EDBB3  ████  User message backgrounds
Primary Dark:    #00A078  ████  Hover states
```

### Secondary Colors
```
Secondary Purple: #6C63FF  ████  Bot accents
Secondary Light:  #9C97FF  ████  Bot highlights
Secondary Dark:   #4B44CC  ████  Bot hover states
```

### Background Colors
```
Background:      #F8FAFB  ████  Page background
Paper:          #FFFFFF  ████  Cards, messages
```

### Text Colors
```
Primary Text:    #2D3748  ████  Main content
Secondary Text:  #718096  ████  Descriptions, metadata
```

### Semantic Colors
```
Success:        #48BB78  ████  Success messages
Error:          #F56565  ████  Error states
Warning:        #ED8936  ████  Warnings
Info:           #4299E1  ████  Info messages
```

## Interaction Flows

### 1. Sending a Query
```
User types in ChatInput
    ↓
Presses Enter or clicks Send
    ↓
Message added to chat (User)
    ↓
LoadingIndicator appears
    ↓
API call to /query endpoint
    ↓
Response received
    ↓
Bot message added to chat
    ↓
Chat saved to localStorage
    ↓
LoadingIndicator removed
```

### 2. Viewing Chat History
```
User clicks Menu icon (☰)
    ↓
ChatHistory drawer slides in from left
    ↓
List of chats displayed (newest first)
    ↓
User clicks a chat
    ↓
Messages loaded from that chat
    ↓
Drawer closes
```

### 3. Adjusting Settings
```
User clicks Settings icon (⚙️)
    ↓
QuerySettingsDialog opens
    ↓
User adjusts sliders/switches
    ↓
Values update in real-time
    ↓
User clicks Save
    ↓
Settings applied to next query
    ↓
Dialog closes
```

### 4. Admin Operations
```
User clicks Admin icon
    ↓
AdminPanel drawer slides in from right
    ↓
Statistics loaded automatically
    ↓
User can:
  - View document stats
  - Trigger ingestion
  - Generate metadata
  - View ChromaDB status
    ↓
Operations show success/error alerts
```

## Responsive Behavior

### Desktop (> 900px)
- Full width container (max 900px centered)
- Drawers overlay content
- All features visible
- Comfortable spacing

### Tablet (600px - 900px)
- Slightly narrower container
- Drawers overlay content
- Reduced padding
- Stacked layouts

### Mobile (< 600px)
- Full width content
- Drawers take full screen
- Compact spacing
- Touch-optimized buttons
- Smaller font sizes

## Keyboard Shortcuts

```
Action              Shortcut
─────────────────────────────
Send message        Enter
New line            Shift + Enter
Open menu           Alt + M (custom)
Open settings       Alt + S (custom)
```

## Empty States

### No Messages
```
┌─────────────────────────────┐
│                             │
│          🧠                 │
│    (Large brain icon)       │
│                             │
│   Welcome to ArgRAG         │
│                             │
│   Ask me anything about     │
│   your documents...         │
│                             │
└─────────────────────────────┘
```

### No Chat History
```
┌─────────────────────┐
│  Chat History       │
├─────────────────────┤
│                     │
│   No chat history   │
│        yet          │
│                     │
└─────────────────────┘
```

### No Sources
```
Bot message displays answer only
(no expandable sources section)
```

## Loading States

### Query in Progress
```
┌────────────────────────┐
│  User message          │
└────────────────────────┘
         
    ⏳ Thinking...
    (Circular spinner)
```

### Admin Panel Loading
```
┌─────────────────┐
│  Admin Panel    │
│  [Refresh] 🔄  │
├─────────────────┤
│                 │
│  ⏳ Loading...  │
│                 │
└─────────────────┘
```

## Error States

### API Error
```
┌──────────────────────────────┐
│ ⚠️  Connection failed         │
│  Failed to get response      │
│                         [×]  │
└──────────────────────────────┘
(Snackbar at bottom center)
```

### Bot Error Message
```
┌────────────────────────────┐
│ 🤖 Bot                     │
│  Sorry, I encountered an   │
│  error processing your     │
│  request.                  │
└────────────────────────────┘
```

## Component States

### ChatInput States
- **Default**: Ready for input
- **Typing**: User is typing
- **Disabled**: Query in progress (greyed out)
- **Error**: Red outline (validation error)

### Button States
- **Default**: Normal appearance
- **Hover**: Darker color
- **Active**: Even darker color
- **Disabled**: Greyed out, no interaction
- **Loading**: Spinner inside button

### Message States
- **Sending**: Optimistic UI (shown immediately)
- **Sent**: Confirmed from API
- **Error**: Red border or indicator
- **With Sources**: Expandable accordion

## Animation & Transitions

### Drawer Animations
- Slide in/out from side
- Duration: 300ms
- Easing: ease-in-out

### Message Animations
- Fade in from bottom
- Auto-scroll to new message
- Duration: 200ms

### Button Ripples
- Material-UI ripple effect
- Originates from click point
- Fades after 500ms

### Loading Indicators
- Continuous circular rotation
- Smooth animation
- No janky movements

## Accessibility Features

### Screen Reader Support
- Semantic HTML elements
- ARIA labels on icons
- Role attributes on interactive elements
- Alt text on images

### Keyboard Navigation
- Tab through interactive elements
- Focus indicators visible
- Enter activates buttons
- Escape closes dialogs

### Color Contrast
- WCAG AA compliant
- Text readable on backgrounds
- Sufficient contrast ratios

### Focus Management
- Clear focus outlines
- Logical tab order
- Focus trapped in dialogs
- Focus restored on close

## Performance Considerations

### Optimizations
- React.memo on expensive components
- Virtualized lists for long history
- Debounced API calls
- Lazy loading for drawers
- Efficient re-renders

### Bundle Size
- Code splitting by route
- Dynamic imports for heavy components
- Tree-shaking unused code
- Minification in production

### API Efficiency
- Caching responses
- Batch requests when possible
- Loading states prevent duplicate calls
- Error retry logic

## Browser Compatibility

### Fully Supported
- Chrome 90+
- Firefox 88+
- Safari 14+
- Edge 90+

### Partially Supported
- Chrome 80-89 (some CSS features missing)
- Firefox 78-87
- Safari 13

### Not Supported
- IE 11 (no support)
- Opera Mini
- Very old mobile browsers

---

This visual guide provides a comprehensive overview of the UI structure, flows, and behaviors. Use it as a reference when developing new features or troubleshooting issues.
