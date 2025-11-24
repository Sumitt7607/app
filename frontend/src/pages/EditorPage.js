import React, { useState, useEffect } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { Button } from '../components/ui/button';
import { Input } from '../components/ui/input';
import { Textarea } from '../components/ui/textarea';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '../components/ui/tabs';
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from '../components/ui/dialog';
import { ArrowLeft, Save, Download, Sparkles, Code, Eye, Loader2 } from 'lucide-react';
import axios from 'axios';
import { toast } from 'sonner';
import JSZip from 'jszip';
import { saveAs } from 'file-saver';

const API_URL = process.env.REACT_APP_BACKEND_URL + '/api';

const EditorPage = () => {
  const { projectId } = useParams();
  const navigate = useNavigate();
  const [project, setProject] = useState(null);
  const [htmlContent, setHtmlContent] = useState('');
  const [cssContent, setCssContent] = useState('');
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [aiPrompt, setAiPrompt] = useState('');
  const [aiLoading, setAiLoading] = useState(false);
  const [showExportDialog, setShowExportDialog] = useState(false);
  const [previewKey, setPreviewKey] = useState(0);

  useEffect(() => {
    fetchProject();
  }, [projectId]);

  const fetchProject = async () => {
    try {
      const response = await axios.get(`${API_URL}/projects/${projectId}`);
      setProject(response.data);
      setHtmlContent(response.data.html_content);
      setCssContent(response.data.css_content);
    } catch (error) {
      toast.error('Failed to load project');
      navigate('/dashboard');
    } finally {
      setLoading(false);
    }
  };

  const handleSave = async () => {
    setSaving(true);
    try {
      await axios.put(`${API_URL}/projects/${projectId}`, {
        html_content: htmlContent,
        css_content: cssContent
      });
      toast.success('Project saved successfully');
      setPreviewKey(prev => prev + 1);
    } catch (error) {
      toast.error('Failed to save project');
    } finally {
      setSaving(false);
    }
  };

  const handleAIEdit = async () => {
    if (!aiPrompt.trim()) {
      toast.error('Please enter a prompt');
      return;
    }

    setAiLoading(true);
    try {
      const response = await axios.post(`${API_URL}/ai/edit`, {
        prompt: aiPrompt,
        html_content: htmlContent
      });
      setHtmlContent(response.data.html_content);
      toast.success('AI editing completed');
      setAiPrompt('');
      setPreviewKey(prev => prev + 1);
    } catch (error) {
      toast.error(error.response?.data?.detail || 'AI editing failed');
    } finally {
      setAiLoading(false);
    }
  };

  const handleExportZip = async () => {
    try {
      const response = await axios.post(`${API_URL}/export/zip/${projectId}`, {}, {
        responseType: 'blob'
      });
      
      const blob = new Blob([response.data], { type: 'application/zip' });
      saveAs(blob, `${project.name.replace(/\s+/g, '_')}.zip`);
      toast.success('Project exported as ZIP');
    } catch (error) {
      toast.error('Failed to export project');
    }
  };

  const handleExportHTML = async () => {
    try {
      const response = await axios.get(`${API_URL}/export/html/${projectId}`);
      const blob = new Blob([response.data.html], { type: 'text/html' });
      saveAs(blob, `${project.name.replace(/\s+/g, '_')}.html`);
      toast.success('Exported as HTML');
    } catch (error) {
      toast.error('Failed to export HTML');
    }
  };

  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center">
        <Loader2 className="w-8 h-8 animate-spin text-indigo-600" />
      </div>
    );
  }

  const previewHTML = `
    <!DOCTYPE html>
    <html>
    <head>
      <meta charset="UTF-8">
      <meta name="viewport" content="width=device-width, initial-scale=1.0">
      <style>${cssContent}</style>
    </head>
    <body>
      ${htmlContent}
    </body>
    </html>
  `;

  return (
    <div className="h-screen flex flex-col bg-slate-50">
      {/* Header */}
      <header className="border-b border-slate-200 bg-white px-6 py-3 flex items-center justify-between">
        <div className="flex items-center gap-4">
          <Button variant="ghost" onClick={() => navigate('/dashboard')} data-testid="back-to-dashboard-btn">
            <ArrowLeft className="w-4 h-4 mr-2" />
            Back
          </Button>
          <div>
            <h1 className="text-lg font-semibold text-slate-800" data-testid="project-name">{project?.name}</h1>
            {project?.original_url && (
              <p className="text-xs text-slate-500 truncate max-w-md">{project.original_url}</p>
            )}
          </div>
        </div>
        <div className="flex items-center gap-2">
          <Button variant="outline" onClick={() => setPreviewKey(prev => prev + 1)} data-testid="refresh-preview-btn">
            <Eye className="w-4 h-4 mr-2" />
            Refresh Preview
          </Button>
          <Button variant="outline" onClick={() => setShowExportDialog(true)} data-testid="export-btn">
            <Download className="w-4 h-4 mr-2" />
            Export
          </Button>
          <Button onClick={handleSave} disabled={saving} data-testid="save-btn">
            <Save className="w-4 h-4 mr-2" />
            {saving ? 'Saving...' : 'Save'}
          </Button>
        </div>
      </header>

      {/* Main Content */}
      <div className="flex-1 flex overflow-hidden">
        {/* Left Panel - Editor */}
        <div className="w-1/2 border-r border-slate-200 bg-white overflow-auto">
          <Tabs defaultValue="content" className="h-full">
            <TabsList className="w-full justify-start border-b rounded-none bg-slate-50 px-6">
              <TabsTrigger value="content" data-testid="content-tab">Content</TabsTrigger>
              <TabsTrigger value="html" data-testid="html-tab">HTML</TabsTrigger>
              <TabsTrigger value="css" data-testid="css-tab">CSS</TabsTrigger>
              <TabsTrigger value="ai" data-testid="ai-tab">AI Edit</TabsTrigger>
            </TabsList>

            <TabsContent value="content" className="p-6 space-y-4">
              <div>
                <h3 className="text-lg font-semibold mb-4">Visual Editor</h3>
                <p className="text-sm text-slate-600 mb-4">
                  Switch to HTML tab to edit the content directly, or use AI Edit for intelligent modifications.
                </p>
                <div className="bg-blue-50 border border-blue-200 rounded-lg p-4">
                  <p className="text-sm text-blue-800">
                    💡 <strong>Tip:</strong> Use the HTML tab to edit text directly, or try the AI Edit tab to modify content with natural language prompts.
                  </p>
                </div>
              </div>
            </TabsContent>

            <TabsContent value="html" className="p-0">
              <Textarea
                value={htmlContent}
                onChange={(e) => setHtmlContent(e.target.value)}
                className="w-full h-[calc(100vh-180px)] font-mono text-sm border-0 rounded-none resize-none focus-visible:ring-0"
                placeholder="HTML content..."
                data-testid="html-editor"
              />
            </TabsContent>

            <TabsContent value="css" className="p-0">
              <Textarea
                value={cssContent}
                onChange={(e) => setCssContent(e.target.value)}
                className="w-full h-[calc(100vh-180px)] font-mono text-sm border-0 rounded-none resize-none focus-visible:ring-0"
                placeholder="CSS styles..."
                data-testid="css-editor"
              />
            </TabsContent>

            <TabsContent value="ai" className="p-6 space-y-4">
              <div>
                <h3 className="text-lg font-semibold mb-4 flex items-center gap-2">
                  <Sparkles className="w-5 h-5 text-purple-600" />
                  AI Content Editor
                </h3>
                <p className="text-sm text-slate-600 mb-4">
                  Describe how you want to modify the content, and AI will update it while preserving the design.
                </p>

                <div className="space-y-4">
                  <div>
                    <label className="text-sm font-medium mb-2 block">Your Prompt</label>
                    <Textarea
                      value={aiPrompt}
                      onChange={(e) => setAiPrompt(e.target.value)}
                      placeholder="E.g., 'Make the content more professional and formal' or 'Change all references from Product to Service'"
                      rows={6}
                      className="resize-none"
                      data-testid="ai-prompt-input"
                    />
                  </div>

                  <Button
                    onClick={handleAIEdit}
                    disabled={aiLoading || !aiPrompt.trim()}
                    className="w-full bg-gradient-to-r from-purple-600 to-pink-600 hover:from-purple-700 hover:to-pink-700"
                    data-testid="ai-edit-btn"
                  >
                    {aiLoading ? (
                      <>
                        <Loader2 className="w-4 h-4 mr-2 animate-spin" />
                        Processing...
                      </>
                    ) : (
                      <>
                        <Sparkles className="w-4 h-4 mr-2" />
                        Apply AI Edit
                      </>
                    )}
                  </Button>

                  <div className="bg-amber-50 border border-amber-200 rounded-lg p-4">
                    <p className="text-xs text-amber-800">
                      <strong>Note:</strong> AI editing preserves the HTML structure and styling while modifying text content. Review changes before saving.
                    </p>
                  </div>
                </div>
              </div>
            </TabsContent>
          </Tabs>
        </div>

        {/* Right Panel - Preview */}
        <div className="w-1/2 bg-slate-100 overflow-auto">
          <div className="sticky top-0 bg-slate-200 px-6 py-3 border-b border-slate-300">
            <h3 className="text-sm font-semibold text-slate-700">Live Preview</h3>
          </div>
          <div className="p-6">
            <div className="bg-white shadow-lg rounded-lg overflow-hidden" data-testid="preview-frame">
              <iframe
                key={previewKey}
                srcDoc={previewHTML}
                title="Preview"
                className="w-full h-[calc(100vh-160px)] border-0"
                sandbox="allow-same-origin"
              />
            </div>
          </div>
        </div>
      </div>

      {/* Export Dialog */}
      <Dialog open={showExportDialog} onOpenChange={setShowExportDialog}>
        <DialogContent data-testid="export-dialog">
          <DialogHeader>
            <DialogTitle>Export Project</DialogTitle>
          </DialogHeader>
          <div className="space-y-3 py-4">
            <Button
              variant="outline"
              className="w-full justify-start"
              onClick={() => {
                handleExportZip();
                setShowExportDialog(false);
              }}
              data-testid="export-zip-btn"
            >
              <Download className="w-4 h-4 mr-2" />
              Download as ZIP (HTML + CSS)
            </Button>
            <Button
              variant="outline"
              className="w-full justify-start"
              onClick={() => {
                handleExportHTML();
                setShowExportDialog(false);
              }}
              data-testid="export-html-btn"
            >
              <Code className="w-4 h-4 mr-2" />
              Download as Single HTML File
            </Button>
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setShowExportDialog(false)} data-testid="export-cancel-btn">
              Close
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
};

export default EditorPage;
