import React from 'react';
import {
  Drawer,
  List,
  ListItem,
  ListItemButton,
  ListItemText,
  IconButton,
  Typography,
  Box,
  Divider,
  Tooltip,
} from '@mui/material';
import { Delete, DeleteSweep } from '@mui/icons-material';

const ChatHistory = ({ open, onClose, chats, onSelectChat, onDeleteChat, onDeleteAll }) => {
  const formatDate = (timestamp) => {
    const date = new Date(timestamp);
    const now = new Date();
    const diffInHours = (now - date) / (1000 * 60 * 60);

    if (diffInHours < 24) {
      return date.toLocaleTimeString('en-US', { hour: '2-digit', minute: '2-digit' });
    } else if (diffInHours < 168) {
      return date.toLocaleDateString('en-US', { weekday: 'short', hour: '2-digit', minute: '2-digit' });
    } else {
      return date.toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' });
    }
  };

  return (
    <Drawer anchor="left" open={open} onClose={onClose}>
      <Box sx={{ width: 320, height: '100%', display: 'flex', flexDirection: 'column' }}>
        <Box sx={{ p: 2, display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <Typography variant="h6" fontWeight={600}>
            Chat History
          </Typography>
          {chats.length > 0 && (
            <Tooltip title="Delete all chats">
              <IconButton
                onClick={onDeleteAll}
                size="small"
                color="error"
              >
                <DeleteSweep />
              </IconButton>
            </Tooltip>
          )}
        </Box>
        
        <Divider />
        
        <List sx={{ flexGrow: 1, overflow: 'auto', p: 1 }}>
          {chats.length === 0 ? (
            <Box sx={{ p: 3, textAlign: 'center' }}>
              <Typography variant="body2" color="text.secondary">
                No chat history yet
              </Typography>
            </Box>
          ) : (
            chats.map((chat) => (
              <ListItem
                key={chat.id}
                disablePadding
                secondaryAction={
                  <IconButton
                    edge="end"
                    onClick={(e) => {
                      e.stopPropagation();
                      onDeleteChat(chat.id);
                    }}
                    size="small"
                    color="error"
                  >
                    <Delete fontSize="small" />
                  </IconButton>
                }
                sx={{ mb: 0.5 }}
              >
                <ListItemButton
                  onClick={() => {
                    onSelectChat(chat);
                    onClose();
                  }}
                  sx={{
                    borderRadius: 2,
                    '&:hover': {
                      bgcolor: 'action.hover',
                    },
                  }}
                >
                  <ListItemText
                    primary={
                      <Typography
                        variant="body2"
                        noWrap
                        sx={{ fontWeight: 500, mb: 0.5 }}
                      >
                        {chat.query || 'Untitled'}
                      </Typography>
                    }
                    secondary={
                      <Typography variant="caption" color="text.secondary">
                        {formatDate(chat.timestamp)}
                      </Typography>
                    }
                  />
                </ListItemButton>
              </ListItem>
            ))
          )}
        </List>
      </Box>
    </Drawer>
  );
};

export default ChatHistory;
