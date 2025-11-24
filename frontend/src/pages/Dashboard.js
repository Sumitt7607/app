import React, { useState, useEffect } from 'react';
import { useAuth } from '../contexts/AuthContext';
import { useNavigate } from 'react-router-dom';
import { Button } from '../components/ui/button';
import { Input } from '../components/ui/input';
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from '../components/ui/dialog';
import { Card, CardContent, CardHeader, CardTitle } from '../components/ui/card';
import { Copy, LogOut, Plus, Trash2, FileText, Link as LinkIcon, Clock, Upload } from 'lucide-react';
import axios from 'axios';
import { toast } from 'sonner';

const API_URL = process.env.REACT_APP_BACKEND_URL + '/api';

const Dashboard = () => {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [projects, setProjects] = useState([]);
  const [loading, setLoading] = useState(true);
  const [showCloneDialog, setShowCloneDialog] = useState(false);
  const [showUploadDialog, setShowUploadDialog] = useState(false);
  const [cloneUrl, setCloneUrl] = useState('');
  const [cloning, setCloning] = useState(false);
  const [htmlFile, setHtmlFile] = useState(null);
  const [cssFile, setCssFile] = useState(null);

  useEffect(() => {
    fetchProjects();
  }, []);

  const fetchProjects = async () => {
    try {
      const response = await axios.get(`${API_URL}/projects`);
      setProjects(response.data);
    } catch (error) {
      toast.error('Failed to load projects');
    } finally {
      setLoading(false);
    }
  };

  const handleClone = async () => {
    if (!cloneUrl) {
      toast.error('Please enter a URL');
      return;
    }

    setCloning(true);
    try {
      const response = await axios.post(`${API_URL}/clone`, { url: cloneUrl });
      toast.success('Website cloned successfully!');
      setShowCloneDialog(false);
      setCloneUrl('');
      navigate(`/editor/${response.data.id}`);
    } catch (error) {
      toast.error(error.response?.data?.detail || 'Failed to clone website');
    } finally {
      setCloning(false);
    }
  };

  const handleUpload = async () => {
    if (!htmlFile) {
      toast.error('Please select an HTML file');
      return;
    }

    setCloning(true);
    try {
      const formData = new FormData();
      formData.append('html_file', htmlFile);
      if (cssFile) {
        formData.append('css_file', cssFile);
      }

      const response = await axios.post(`${API_URL}/clone/upload`, formData, {
        headers: { 'Content-Type': 'multipart/form-data' }
      });
      
      toast.success('Files uploaded successfully!');
      setShowUploadDialog(false);
      setHtmlFile(null);
      setCssFile(null);
      navigate(`/editor/${response.data.id}`);
    } catch (error) {
      toast.error(error.response?.data?.detail || 'Failed to upload files');
    } finally {
      setCloning(false);
    }
  };

  const handleDelete = async (projectId) => {
    if (!window.confirm('Are you sure you want to delete this project?')) return;

    try {
      await axios.delete(`${API_URL}/projects/${projectId}`);
      toast.success('Project deleted');
      fetchProjects();
    } catch (error) {
      toast.error('Failed to delete project');
    }
  };

  const handleDuplicate = async (projectId) => {
    try {
      await axios.post(`${API_URL}/projects/${projectId}/duplicate`);
      toast.success('Project duplicated');
      fetchProjects();
    } catch (error) {
      toast.error('Failed to duplicate project');
    }
  };

  const formatDate = (dateString) => {
    return new Date(dateString).toLocaleDateString('en-US', {
      year: 'numeric',
      month: 'short',
      day: 'numeric'
    });
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-50 via-blue-50 to-indigo-100">
      {/* Header */}
      <header className="border-b border-slate-200 bg-white/80 backdrop-blur-sm sticky top-0 z-50">
        <div className="max-w-7xl mx-auto px-6 py-4 flex justify-between items-center">
          <div className="flex items-center gap-2">
            <div className="w-10 h-10 bg-gradient-to-br from-indigo-600 to-purple-600 rounded-xl flex items-center justify-center">
              <Copy className="w-6 h-6 text-white" />
            </div>
            <span className="text-2xl font-bold bg-gradient-to-r from-indigo-600 to-purple-600 bg-clip-text text-transparent">PixelTwin Studio</span>
          </div>
          <div className="flex items-center gap-4">
            <span className="text-sm text-slate-600" data-testid="user-name">Welcome, {user?.name}</span>
            <Button variant="outline" onClick={logout} data-testid="logout-btn">
              <LogOut className="w-4 h-4 mr-2" />
              Logout
            </Button>
          </div>
        </div>
      </header>

      {/* Main Content */}
      <div className="max-w-7xl mx-auto px-6 py-12">
        {/* Actions */}
        <div className="mb-8 flex flex-col sm:flex-row gap-4">
          <Button
            onClick={() => setShowCloneDialog(true)}
            className="bg-gradient-to-r from-indigo-600 to-purple-600 hover:from-indigo-700 hover:to-purple-700 py-6"
            data-testid="clone-website-btn"
          >
            <Copy className="w-5 h-5 mr-2" />
            Clone Website
          </Button>
          <Button
            onClick={() => setShowUploadDialog(true)}
            variant="outline"
            className="py-6"
            data-testid="upload-files-btn"
          >
            <Upload className="w-5 h-5 mr-2" />
            Upload Files
          </Button>
        </div>

        {/* Projects */}
        <div>
          <h2 className="text-3xl font-bold text-slate-800 mb-6">Your Projects</h2>
          
          {loading ? (
            <div className="text-center py-12">
              <div className="text-lg text-slate-600">Loading projects...</div>
            </div>
          ) : projects.length === 0 ? (
            <Card className="border-2 border-dashed border-slate-300" data-testid="no-projects-card">
              <CardContent className="text-center py-12">
                <div className="w-16 h-16 bg-slate-100 rounded-full flex items-center justify-center mx-auto mb-4">
                  <FileText className="w-8 h-8 text-slate-400" />
                </div>
                <h3 className="text-xl font-semibold text-slate-700 mb-2">No projects yet</h3>
                <p className="text-slate-500 mb-6">Clone your first website to get started</p>
                <Button onClick={() => setShowCloneDialog(true)} data-testid="no-projects-clone-btn">
                  <Plus className="w-4 h-4 mr-2" />
                  Clone Website
                </Button>
              </CardContent>
            </Card>
          ) : (
            <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-6">
              {projects.map((project) => (
                <Card key={project.id} className="hover:shadow-lg transition-shadow" data-testid={`project-card-${project.id}`}>
                  <CardHeader>
                    <CardTitle className="text-lg line-clamp-1">{project.name}</CardTitle>
                  </CardHeader>
                  <CardContent>
                    {project.original_url && (
                      <div className="flex items-center gap-2 text-sm text-slate-600 mb-3">
                        <LinkIcon className="w-4 h-4" />
                        <span className="truncate">{project.original_url}</span>
                      </div>
                    )}
                    <div className="flex items-center gap-2 text-sm text-slate-500 mb-4">
                      <Clock className="w-4 h-4" />
                      <span>Updated {formatDate(project.updated_at)}</span>
                    </div>
                    <div className="flex gap-2">
                      <Button
                        onClick={() => navigate(`/editor/${project.id}`)}
                        className="flex-1"
                        data-testid={`open-editor-btn-${project.id}`}
                      >
                        Open Editor
                      </Button>
                      <Button
                        variant="outline"
                        onClick={() => handleDuplicate(project.id)}
                        data-testid={`duplicate-btn-${project.id}`}
                      >
                        <Copy className="w-4 h-4" />
                      </Button>
                      <Button
                        variant="outline"
                        onClick={() => handleDelete(project.id)}
                        data-testid={`delete-btn-${project.id}`}
                      >
                        <Trash2 className="w-4 h-4" />
                      </Button>
                    </div>
                  </CardContent>
                </Card>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Clone Dialog */}
      <Dialog open={showCloneDialog} onOpenChange={setShowCloneDialog}>
        <DialogContent data-testid="clone-dialog">
          <DialogHeader>
            <DialogTitle>Clone Website</DialogTitle>
          </DialogHeader>
          <div className="space-y-4 py-4">
            <div>
              <label className="text-sm font-medium mb-2 block">Website URL</label>
              <Input
                placeholder="https://example.com"
                value={cloneUrl}
                onChange={(e) => setCloneUrl(e.target.value)}
                data-testid="clone-url-input"
              />
            </div>
            <p className="text-sm text-slate-500">
              Enter the URL of the website you want to clone. Make sure you have permission to clone it.
            </p>
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setShowCloneDialog(false)} data-testid="clone-cancel-btn">
              Cancel
            </Button>
            <Button onClick={handleClone} disabled={cloning} data-testid="clone-submit-btn">
              {cloning ? 'Cloning...' : 'Clone Website'}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* Upload Dialog */}
      <Dialog open={showUploadDialog} onOpenChange={setShowUploadDialog}>
        <DialogContent data-testid="upload-dialog">
          <DialogHeader>
            <DialogTitle>Upload HTML/CSS Files</DialogTitle>
          </DialogHeader>
          <div className="space-y-4 py-4">
            <div>
              <label className="text-sm font-medium mb-2 block">HTML File *</label>
              <Input
                type="file"
                accept=".html,.htm"
                onChange={(e) => setHtmlFile(e.target.files[0])}
                data-testid="html-file-input"
              />
            </div>
            <div>
              <label className="text-sm font-medium mb-2 block">CSS File (Optional)</label>
              <Input
                type="file"
                accept=".css"
                onChange={(e) => setCssFile(e.target.files[0])}
                data-testid="css-file-input"
              />
            </div>
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setShowUploadDialog(false)} data-testid="upload-cancel-btn">
              Cancel
            </Button>
            <Button onClick={handleUpload} disabled={cloning} data-testid="upload-submit-btn">
              {cloning ? 'Uploading...' : 'Upload'}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
};

export default Dashboard;
