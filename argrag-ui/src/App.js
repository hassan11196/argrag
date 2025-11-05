import React, { useState, useEffect, useRef } from 'react';
import {
  ThemeProvider,
  CssBaseline,
  Box,
  AppBar,
  Toolbar,
  Typography,
  IconButton,
  Container,
  Alert,
  Snackbar,
  Tooltip,
  Fab,
} from '@mui/material';
import {
  Menu as MenuIcon,
  AdminPanelSettings,
  Add,
  Psychology,
} from '@mui/icons-material';

import { theme } from './theme';
import api from './services/api';
import storage from './utils/storage';

import ChatMessage from './components/ChatMessage';
import ChatInput from './components/ChatInput';
import ChatHistory from './components/ChatHistory';
import QuerySettingsDialog from './components/QuerySettingsDialog';
import AdminPanel from './components/AdminPanel';
import LoadingIndicator from './components/LoadingIndicator';

function App() {
  const [messages, setMessages] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [chatHistory, setChatHistory] = useState([]);
  
  const [historyOpen, setHistoryOpen] = useState(false);
  const [adminOpen, setAdminOpen] = useState(false);
  const [settingsOpen, setSettingsOpen] = useState(false);
  
  const [querySettings, setQuerySettings] = useState({
    top_k: 20,
    score_threshold: 0.2,
    use_mmr: false,
    mmr_lambda: 0.5,
  });

  const messagesEndRef = useRef(null);

  // Load chat history on mount
  useEffect(() => {
    const history = storage.getAllChats();
    setChatHistory(history);
  }, []);

  // Auto-scroll to bottom
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  const handleSendMessage = async (text) => {
    const userMessage = { text, isUser: true };
    setMessages((prev) => [...prev, userMessage]);
    setLoading(true);
    setError(null);

    try {
      const payload = {
        query: text,
        ...querySettings,
      };
      
      const response = await api.query(payload);
      
      const botMessage = {
        text: response.answer,
        isUser: false,
        results: response.results,
      };
      
      setMessages((prev) => [...prev, botMessage]);

      // Save to chat history
      const chat = {
        query: text,
        answer: response.answer,
        results: response.results,
        settings: querySettings,
      };
      storage.saveChat(chat);
      
      // Reload history
      const history = storage.getAllChats();
      setChatHistory(history);
    } catch (err) {
      setError(err.response?.data?.detail || err.message || 'Failed to get response');
      const errorMessage = {
        text: 'Sorry, I encountered an error processing your request.',
        isUser: false,
      };
      setMessages((prev) => [...prev, errorMessage]);
    } finally {
      setLoading(false);
    }
  };

  const handleSelectChat = (chat) => {
    setMessages([
      { text: chat.query, isUser: true },
      { text: chat.answer, isUser: false, results: chat.results },
    ]);
  };

  const handleDeleteChat = (chatId) => {
    storage.deleteChat(chatId);
    const history = storage.getAllChats();
    setChatHistory(history);
  };

  const handleDeleteAllChats = () => {
    if (window.confirm('Are you sure you want to delete all chat history?')) {
      storage.deleteAllChats();
      setChatHistory([]);
    }
  };

  const handleNewChat = () => {
    setMessages([]);
  };

  const handleSaveSettings = (settings) => {
    setQuerySettings(settings);
  };

  return (
    <ThemeProvider theme={theme}>
      <CssBaseline />
      <Box sx={{ display: 'flex', flexDirection: 'column', height: '100vh' }}>
        {/* App Bar */}
        <AppBar position="static" elevation={0} sx={{ borderBottom: 1, borderColor: 'divider' }}>
          <Toolbar>
            <IconButton
              color="inherit"
              edge="start"
              onClick={() => setHistoryOpen(true)}
              sx={{ mr: 2 }}
            >
              <MenuIcon />
            </IconButton>
            
            <Psychology sx={{ mr: 1 }} />
            
            <Typography variant="h6" component="div" sx={{ flexGrow: 1, fontWeight: 700 }}>
              ArgRAG Chat
            </Typography>
            
            <Tooltip title="New Chat">
              <IconButton color="inherit" onClick={handleNewChat}>
                <Add />
              </IconButton>
            </Tooltip>
            
            <Tooltip title="Admin Panel">
              <IconButton color="inherit" onClick={() => setAdminOpen(true)}>
                <AdminPanelSettings />
              </IconButton>
            </Tooltip>
          </Toolbar>
        </AppBar>

        {/* Main Content */}
        <Container
          maxWidth="md"
          sx={{
            flexGrow: 1,
            overflow: 'auto',
            py: 3,
            display: 'flex',
            flexDirection: 'column',
          }}
        >
          {messages.length === 0 ? (
            <Box
              sx={{
                flexGrow: 1,
                display: 'flex',
                flexDirection: 'column',
                alignItems: 'center',
                justifyContent: 'center',
                textAlign: 'center',
                gap: 2,
              }}
            >
              <Psychology sx={{ fontSize: 80, color: 'primary.main', opacity: 0.5 }} />
              <Typography variant="h4" fontWeight={600} color="text.primary">
                Welcome to ArgRAG
              </Typography>
              <Typography variant="body1" color="text.secondary" sx={{ maxWidth: 500 }}>
                Ask me anything about your documents. I'll search through the knowledge base
                and provide relevant answers with sources.
              </Typography>
            </Box>
          ) : (
            <>
              {messages.map((message, index) => (
                <ChatMessage key={index} message={message} isUser={message.isUser} />
              ))}
              {loading && <LoadingIndicator message="Thinking..." />}
              <div ref={messagesEndRef} />
            </>
          )}
        </Container>

        {/* Chat Input */}
        <Container maxWidth="md" sx={{ py: 2 }}>
          <ChatInput
            onSend={handleSendMessage}
            onSettingsClick={() => setSettingsOpen(true)}
            loading={loading}
          />
        </Container>

        {/* Drawers and Dialogs */}
        <ChatHistory
          open={historyOpen}
          onClose={() => setHistoryOpen(false)}
          chats={chatHistory}
          onSelectChat={handleSelectChat}
          onDeleteChat={handleDeleteChat}
          onDeleteAll={handleDeleteAllChats}
        />

        <AdminPanel open={adminOpen} onClose={() => setAdminOpen(false)} />

        <QuerySettingsDialog
          open={settingsOpen}
          onClose={() => setSettingsOpen(false)}
          settings={querySettings}
          onSave={handleSaveSettings}
        />

        {/* Error Snackbar */}
        <Snackbar
          open={!!error}
          autoHideDuration={6000}
          onClose={() => setError(null)}
          anchorOrigin={{ vertical: 'bottom', horizontal: 'center' }}
        >
          <Alert onClose={() => setError(null)} severity="error" sx={{ width: '100%' }}>
            {error}
          </Alert>
        </Snackbar>

        {/* Floating Action Button for New Chat */}
        {messages.length > 0 && (
          <Fab
            color="primary"
            aria-label="new chat"
            onClick={handleNewChat}
            sx={{
              position: 'fixed',
              bottom: 100,
              right: 24,
            }}
          >
            <Add />
          </Fab>
        )}
      </Box>
    </ThemeProvider>
  );
}

export default App;
