import React from 'react';
import { Box, Paper, Typography, Chip, Accordion, AccordionSummary, AccordionDetails } from '@mui/material';
import { Person, SmartToy, ExpandMore, Score } from '@mui/icons-material';

const ChatMessage = ({ message, isUser }) => {
  const hasResults = message.results && message.results.length > 0;

  return (
    <Box
      sx={{
        display: 'flex',
        justifyContent: isUser ? 'flex-end' : 'flex-start',
        mb: 2,
      }}
    >
      <Box
        sx={{
          display: 'flex',
          flexDirection: isUser ? 'row-reverse' : 'row',
          alignItems: 'flex-start',
          maxWidth: '80%',
        }}
      >
        <Box
          sx={{
            width: 40,
            height: 40,
            borderRadius: '50%',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            bgcolor: isUser ? 'primary.main' : 'secondary.main',
            color: 'white',
            flexShrink: 0,
            mx: 1,
          }}
        >
          {isUser ? <Person /> : <SmartToy />}
        </Box>
        
        <Box sx={{ flexGrow: 1 }}>
          <Paper
            elevation={1}
            sx={{
              p: 2,
              bgcolor: isUser ? 'primary.light' : 'background.paper',
              color: isUser ? 'white' : 'text.primary',
              borderRadius: 2,
            }}
          >
            <Typography
              variant="body1"
              sx={{
                whiteSpace: 'pre-wrap',
                wordBreak: 'break-word',
              }}
            >
              {message.text}
            </Typography>
          </Paper>

          {!isUser && hasResults && (
            <Box sx={{ mt: 1 }}>
              <Accordion
                elevation={0}
                sx={{
                  bgcolor: 'background.paper',
                  '&:before': { display: 'none' },
                }}
              >
                <AccordionSummary expandIcon={<ExpandMore />}>
                  <Typography variant="body2" color="text.secondary">
                    View {message.results.length} source{message.results.length !== 1 ? 's' : ''}
                  </Typography>
                </AccordionSummary>
                <AccordionDetails>
                  <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1 }}>
                    {message.results.map((result, index) => (
                      <Paper key={index} variant="outlined" sx={{ p: 1.5 }}>
                        <Box sx={{ display: 'flex', alignItems: 'center', mb: 1, gap: 1 }}>
                          <Chip
                            icon={<Score />}
                            label={`Score: ${result.score.toFixed(3)}`}
                            size="small"
                            color="primary"
                            variant="outlined"
                          />
                          {result.metadata?.source_path && (
                            <Chip
                              label={result.metadata.source_path}
                              size="small"
                              variant="outlined"
                            />
                          )}
                          
                        </Box>
                        <Typography
                          variant="body2"
                          sx={{
                            color: 'text.secondary',
                            fontSize: '0.875rem',
                            maxHeight: 100,
                            overflow: 'auto',
                          }}
                        >
                          {result.text}
                        </Typography>
                      </Paper>
                    ))}
                  </Box>
                </AccordionDetails>
              </Accordion>
            </Box>
          )}
        </Box>
      </Box>
    </Box>
  );
};

export default ChatMessage;
