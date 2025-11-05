import React, { useState } from 'react';
import { TextField, IconButton, Paper, Tooltip } from '@mui/material';
import { Send, Settings } from '@mui/icons-material';

const ChatInput = ({ onSend, onSettingsClick, loading = false }) => {
  const [input, setInput] = useState('');

  const handleSubmit = (e) => {
    e.preventDefault();
    if (input.trim() && !loading) {
      onSend(input.trim());
      setInput('');
    }
  };

  const handleKeyPress = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSubmit(e);
    }
  };

  return (
    <Paper
      component="form"
      onSubmit={handleSubmit}
      elevation={3}
      sx={{
        p: 2,
        display: 'flex',
        alignItems: 'flex-end',
        gap: 1,
        borderRadius: 3,
      }}
    >
      <Tooltip title="Query Settings">
        <IconButton
          onClick={onSettingsClick}
          color="primary"
          sx={{ mb: 0.5 }}
        >
          <Settings />
        </IconButton>
      </Tooltip>
      
      <TextField
        fullWidth
        multiline
        maxRows={4}
        value={input}
        onChange={(e) => setInput(e.target.value)}
        onKeyPress={handleKeyPress}
        placeholder="Ask a question..."
        variant="outlined"
        disabled={loading}
        sx={{
          '& .MuiOutlinedInput-root': {
            borderRadius: 2,
          },
        }}
      />
      
      <Tooltip title="Send message">
        <span>
          <IconButton
            type="submit"
            color="primary"
            disabled={!input.trim() || loading}
            sx={{
              bgcolor: 'primary.main',
              color: 'white',
              mb: 0.5,
              '&:hover': {
                bgcolor: 'primary.dark',
              },
              '&.Mui-disabled': {
                bgcolor: 'action.disabledBackground',
              },
            }}
          >
            <Send />
          </IconButton>
        </span>
      </Tooltip>
    </Paper>
  );
};

export default ChatInput;
