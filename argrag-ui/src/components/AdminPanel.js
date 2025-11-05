import React, { useState, useEffect } from 'react';
import {
  Drawer,
  Box,
  Typography,
  Button,
  Divider,
  List,
  ListItem,
  ListItemText,
  CircularProgress,
  Chip,
  Alert,
  Accordion,
  AccordionSummary,
  AccordionDetails,
  Card,
  CardContent,
  Grid,
} from '@mui/material';
import {
  ExpandMore,
  Refresh,
  Storage,
  Description,
  Assessment,
  Cloud,
} from '@mui/icons-material';
import api from '../services/api';

const AdminPanel = ({ open, onClose }) => {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [success, setSuccess] = useState(null);
  
  const [documentStats, setDocumentStats] = useState(null);
  const [chromaStats, setChromaStats] = useState(null);
  const [metadataSummary, setMetadataSummary] = useState(null);
  const [documents, setDocuments] = useState([]);

  const fetchData = async () => {
    setLoading(true);
    setError(null);
    try {
      const [docStats, chroma, metadata, docs] = await Promise.all([
        api.getDocumentStats().catch(() => null),
        api.getChromaStats().catch(() => null),
        api.getMetadataSummary().catch(() => null),
        api.listDocuments().catch(() => ({ documents: [] })),
      ]);
      
      setDocumentStats(docStats);
      setChromaStats(chroma);
      setMetadataSummary(metadata);
      setDocuments(docs.documents || []);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (open) {
      fetchData();
    }
  }, [open]);

  const handleTriggerIngest = async () => {
    setLoading(true);
    setError(null);
    setSuccess(null);
    try {
      await api.triggerFullIngest();
      setSuccess('Ingestion completed successfully');
      await fetchData();
    } catch (err) {
      setError(`Ingestion failed: ${err.message}`);
    } finally {
      setLoading(false);
    }
  };

  const handleGenerateMetadata = async (incremental) => {
    setLoading(true);
    setError(null);
    setSuccess(null);
    try {
      await api.generateMetadata(incremental);
      setSuccess(`Metadata generation ${incremental ? '(incremental)' : '(full)'} completed`);
      await fetchData();
    } catch (err) {
      setError(`Metadata generation failed: ${err.message}`);
    } finally {
      setLoading(false);
    }
  };

  return (
    <Drawer anchor="right" open={open} onClose={onClose}>
      <Box sx={{ width: 400, p: 2, height: '100%', overflow: 'auto' }}>
        <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', mb: 2 }}>
          <Typography variant="h6" fontWeight={600}>
            Admin Panel
          </Typography>
          <Button
            startIcon={<Refresh />}
            onClick={fetchData}
            disabled={loading}
            size="small"
          >
            Refresh
          </Button>
        </Box>

        {error && (
          <Alert severity="error" sx={{ mb: 2 }} onClose={() => setError(null)}>
            {error}
          </Alert>
        )}

        {success && (
          <Alert severity="success" sx={{ mb: 2 }} onClose={() => setSuccess(null)}>
            {success}
          </Alert>
        )}

        <Divider sx={{ mb: 2 }} />

        {/* Actions */}
        <Box sx={{ mb: 3 }}>
          <Typography variant="subtitle2" gutterBottom fontWeight={600}>
            Actions
          </Typography>
          <Box sx={{ display: 'flex', flexDirection: 'column', gap: 1 }}>
            <Button
              variant="contained"
              onClick={handleTriggerIngest}
              disabled={loading}
              startIcon={loading ? <CircularProgress size={16} /> : <Storage />}
            >
              Trigger Full Ingestion
            </Button>
            <Button
              variant="outlined"
              onClick={() => handleGenerateMetadata(false)}
              disabled={loading}
              startIcon={<Assessment />}
            >
              Generate Metadata (Full)
            </Button>
            <Button
              variant="outlined"
              onClick={() => handleGenerateMetadata(true)}
              disabled={loading}
              startIcon={<Assessment />}
            >
              Generate Metadata (Incremental)
            </Button>
          </Box>
        </Box>

        <Divider sx={{ mb: 2 }} />

        {/* Document Stats */}
        {documentStats && (
          <Accordion defaultExpanded>
            <AccordionSummary expandIcon={<ExpandMore />}>
              <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
                <Description />
                <Typography variant="subtitle2" fontWeight={600}>
                  Document Statistics
                </Typography>
              </Box>
            </AccordionSummary>
            <AccordionDetails>
              <Grid container spacing={1}>
                <Grid item xs={6}>
                  <Card variant="outlined">
                    <CardContent sx={{ p: 1.5, '&:last-child': { pb: 1.5 } }}>
                      <Typography variant="caption" color="text.secondary">
                        Total Documents
                      </Typography>
                      <Typography variant="h6">{documentStats.total_documents}</Typography>
                    </CardContent>
                  </Card>
                </Grid>
                <Grid item xs={6}>
                  <Card variant="outlined">
                    <CardContent sx={{ p: 1.5, '&:last-child': { pb: 1.5 } }}>
                      <Typography variant="caption" color="text.secondary">
                        Total Chunks
                      </Typography>
                      <Typography variant="h6">{documentStats.total_chunks}</Typography>
                    </CardContent>
                  </Card>
                </Grid>
              </Grid>
              {documentStats.by_type && Object.keys(documentStats.by_type).length > 0 && (
                <Box sx={{ mt: 2 }}>
                  <Typography variant="caption" color="text.secondary">
                    By Type
                  </Typography>
                  <Box sx={{ display: 'flex', flexWrap: 'wrap', gap: 0.5, mt: 0.5 }}>
                    {Object.entries(documentStats.by_type).map(([type, count]) => (
                      <Chip key={type} label={`${type}: ${count}`} size="small" />
                    ))}
                  </Box>
                </Box>
              )}
            </AccordionDetails>
          </Accordion>
        )}

        {/* ChromaDB Stats */}
        {chromaStats && (
          <Accordion>
            <AccordionSummary expandIcon={<ExpandMore />}>
              <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
                <Cloud />
                <Typography variant="subtitle2" fontWeight={600}>
                  ChromaDB Collections
                </Typography>
              </Box>
            </AccordionSummary>
            <AccordionDetails>
              <Typography variant="body2" color="text.secondary" gutterBottom>
                Total Collections: {chromaStats.total_collections}
              </Typography>
              <List dense>
                {chromaStats.collections.map((collection) => (
                  <ListItem key={collection.name}>
                    <ListItemText
                      primary={collection.name}
                      secondary={`${collection.count} items`}
                    />
                  </ListItem>
                ))}
              </List>
            </AccordionDetails>
          </Accordion>
        )}

        {/* Metadata Summary */}
        {metadataSummary && !metadataSummary.message && (
          <Accordion>
            <AccordionSummary expandIcon={<ExpandMore />}>
              <Typography variant="subtitle2" fontWeight={600}>
                Metadata Summary
              </Typography>
            </AccordionSummary>
            <AccordionDetails>
              {metadataSummary.summary && (
                <Typography variant="body2" color="text.secondary" paragraph>
                  {metadataSummary.summary}
                </Typography>
              )}
              {metadataSummary.topics && metadataSummary.topics.length > 0 && (
                <Box sx={{ mb: 2 }}>
                  <Typography variant="caption" color="text.secondary">
                    Topics
                  </Typography>
                  <Box sx={{ display: 'flex', flexWrap: 'wrap', gap: 0.5, mt: 0.5 }}>
                    {metadataSummary.topics.map((topic, idx) => (
                      <Chip key={idx} label={topic} size="small" color="primary" variant="outlined" />
                    ))}
                  </Box>
                </Box>
              )}
            </AccordionDetails>
          </Accordion>
        )}

        {/* Recent Documents */}
        {documents.length > 0 && (
          <Accordion>
            <AccordionSummary expandIcon={<ExpandMore />}>
              <Typography variant="subtitle2" fontWeight={600}>
                Recent Documents ({documents.length})
              </Typography>
            </AccordionSummary>
            <AccordionDetails>
              <List dense sx={{ maxHeight: 300, overflow: 'auto' }}>
                {documents.slice(0, 20).map((doc, idx) => (
                  <ListItem key={idx}>
                    <ListItemText
                      primary={
                        <Typography variant="body2" noWrap>
                          {doc.path.split('/').pop()}
                        </Typography>
                      }
                      secondary={
                        <Typography variant="caption" color="text.secondary" noWrap>
                          {doc.path}
                        </Typography>
                      }
                    />
                  </ListItem>
                ))}
              </List>
            </AccordionDetails>
          </Accordion>
        )}
      </Box>
    </Drawer>
  );
};

export default AdminPanel;
