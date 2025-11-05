import React, { useState, useEffect } from 'react';
import {
  Dialog,
  DialogTitle,
  DialogContent,
  DialogActions,
  Button,
  TextField,
  Slider,
  Typography,
  Box,
  Switch,
  FormControlLabel,
  Divider,
} from '@mui/material';

const QuerySettingsDialog = ({ open, onClose, settings, onSave }) => {
  const [localSettings, setLocalSettings] = useState(settings);

  useEffect(() => {
    setLocalSettings(settings);
  }, [settings, open]);

  const handleChange = (field, value) => {
    setLocalSettings((prev) => ({
      ...prev,
      [field]: value,
    }));
  };

  const handleSave = () => {
    onSave(localSettings);
    onClose();
  };

  const handleReset = () => {
    const defaultSettings = {
      top_k: 5,
      score_threshold: 0.0,
      use_mmr: false,
      mmr_lambda: 0.5,
    };
    setLocalSettings(defaultSettings);
  };

  return (
    <Dialog open={open} onClose={onClose} maxWidth="sm" fullWidth>
      <DialogTitle>Query Settings</DialogTitle>
      <DialogContent>
        <Box sx={{ pt: 2, display: 'flex', flexDirection: 'column', gap: 3 }}>
          <Box>
            <Typography gutterBottom variant="body2" color="text.secondary">
              Number of results (top_k)
            </Typography>
            <Box sx={{ display: 'flex', alignItems: 'center', gap: 2 }}>
              <Slider
                value={localSettings.top_k}
                onChange={(e, value) => handleChange('top_k', value)}
                min={5}
                max={50}
                marks
                valueLabelDisplay="auto"
                sx={{ flexGrow: 1 }}
              />
              <TextField
                value={localSettings.top_k}
                onChange={(e) => handleChange('top_k', parseInt(e.target.value) || 1)}
                type="number"
                size="small"
                sx={{ width: 70 }}
                inputProps={{ min: 1, max: 20 }}
              />
            </Box>
          </Box>

          <Box>
            <Typography gutterBottom variant="body2" color="text.secondary">
              Score threshold (0.0 - 1.0)
            </Typography>
            <Box sx={{ display: 'flex', alignItems: 'center', gap: 2 }}>
              <Slider
                value={localSettings.score_threshold}
                onChange={(e, value) => handleChange('score_threshold', value)}
                min={0}
                max={1}
                step={0.05}
                marks
                valueLabelDisplay="auto"
                sx={{ flexGrow: 1 }}
              />
              <TextField
                value={localSettings.score_threshold}
                onChange={(e) => handleChange('score_threshold', parseFloat(e.target.value) || 0)}
                type="number"
                size="small"
                sx={{ width: 70 }}
                inputProps={{ min: 0, max: 1, step: 0.05 }}
              />
            </Box>
          </Box>

          <Divider />

          <FormControlLabel
            control={
              <Switch
                checked={localSettings.use_mmr}
                onChange={(e) => handleChange('use_mmr', e.target.checked)}
                color="primary"
              />
            }
            label={
              <Box>
                <Typography variant="body2">Use MMR (Maximal Marginal Relevance)</Typography>
                <Typography variant="caption" color="text.secondary">
                  Reduces redundancy in results
                </Typography>
              </Box>
            }
          />

          {localSettings.use_mmr && (
            <Box>
              <Typography gutterBottom variant="body2" color="text.secondary">
                MMR Lambda (0.0 = diverse, 1.0 = relevant)
              </Typography>
              <Box sx={{ display: 'flex', alignItems: 'center', gap: 2 }}>
                <Slider
                  value={localSettings.mmr_lambda}
                  onChange={(e, value) => handleChange('mmr_lambda', value)}
                  min={0}
                  max={1}
                  step={0.1}
                  marks
                  valueLabelDisplay="auto"
                  sx={{ flexGrow: 1 }}
                />
                <TextField
                  value={localSettings.mmr_lambda}
                  onChange={(e) => handleChange('mmr_lambda', parseFloat(e.target.value) || 0)}
                  type="number"
                  size="small"
                  sx={{ width: 70 }}
                  inputProps={{ min: 0, max: 1, step: 0.1 }}
                />
              </Box>
            </Box>
          )}
        </Box>
      </DialogContent>
      <DialogActions>
        <Button onClick={handleReset} color="warning">
          Reset to Default
        </Button>
        <Button onClick={onClose}>Cancel</Button>
        <Button onClick={handleSave} variant="contained">
          Save
        </Button>
      </DialogActions>
    </Dialog>
  );
};

export default QuerySettingsDialog;
