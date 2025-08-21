import { useState } from 'react';
import axios from 'axios';

// Types
import { ProcessingStatus as ProcessingStatusType, ChangelogRequest, AppStep } from './types';

// Components
import Header from './components/Header';
import ErrorAlert from './components/ErrorAlert';
import RepoInput from './components/RepoInput';
import ProcessingStatusComponent from './components/ProcessingStatus';
import ChangelogConfig from './components/ChangelogConfig';
import ChangelogResult from './components/ChangelogResult';
import Footer from './components/Footer';

const API_BASE = 'http://localhost:8000';

function App() {
  const [repoUrl, setRepoUrl] = useState<string>('');
  const [currentStep, setCurrentStep] = useState<AppStep>('input');
  const [processingStatus, setProcessingStatus] = useState<ProcessingStatusType | null>(null);
  const [jobId, setJobId] = useState<string>('');
  const [repoId, setRepoId] = useState<string>('');
  const [changelog, setChangelog] = useState<string>('');
  const [changelogRequest, setChangelogRequest] = useState<ChangelogRequest>({
    since: '2024-01-01',
    until: '',
    max_commits: 50,
    style: 'technical',
    use_rag: true
  });
  const [error, setError] = useState<string>('');
  const [isGenerating, setIsGenerating] = useState<boolean>(false);
  const [forceUpdate, setForceUpdate] = useState<boolean>(false);

  const handleSubmitRepo = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    
    try {
      const response = await axios.post(`${API_BASE}/repos/analyze`, {
        repo_url: repoUrl,
        force_update: forceUpdate
      });
      
      setJobId(response.data.task_id);
      setCurrentStep('processing');
      pollProcessingStatus(response.data.task_id);
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to submit repository');
    }
  };

  const pollProcessingStatus = async (taskId: string) => {
    const poll = async () => {
      try {
        const response = await axios.get(`${API_BASE}/repos/status/${taskId}`);
        setProcessingStatus(response.data);
        
        if (response.data.status === 'completed') {
          setRepoId(response.data.result.repo_id);
          setCurrentStep('ready');
        } else if (response.data.status === 'failed') {
          setError(response.data.error || 'Processing failed');
          setCurrentStep('input');
        } else {
          setTimeout(poll, 2000);
        }
      } catch (err: any) {
        setError('Failed to check processing status');
        setCurrentStep('input');
      }
    };
    poll();
  };

  const handleGenerateChangelog = async () => {
    setIsGenerating(true);
    setError('');
    
    try {
      const response = await axios.post(`${API_BASE}/repos/changelog`, {
        ...changelogRequest,
        repo_id: repoId
      });
      setChangelog(response.data.changelog);
      setCurrentStep('changelog');
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to generate changelog');
    } finally {
      setIsGenerating(false);
    }
  };

  const resetApp = () => {
    setCurrentStep('input');
    setRepoUrl('');
    setJobId('');
    setRepoId('');
    setChangelog('');
    setError('');
    setProcessingStatus(null);
    setForceUpdate(false);
  };

  return (
    <div className="min-h-screen flex flex-col bg-gray-50">
      <Header />

      <main className="flex-1 py-12 px-6 max-w-4xl w-full mx-auto">
        {error && <ErrorAlert message={error} />}

        {currentStep === 'input' && (
          <RepoInput
            repoUrl={repoUrl}
            setRepoUrl={setRepoUrl}
            forceUpdate={forceUpdate}
            setForceUpdate={setForceUpdate}
            onSubmit={handleSubmitRepo}
          />
        )}

        {currentStep === 'processing' && (
          <ProcessingStatusComponent status={processingStatus} />
        )}

        {currentStep === 'ready' && (
          <ChangelogConfig
            changelogRequest={changelogRequest}
            setChangelogRequest={setChangelogRequest}
            isGenerating={isGenerating}
            onGenerate={handleGenerateChangelog}
            onReset={resetApp}
          />
        )}

        {currentStep === 'changelog' && (
          <ChangelogResult
            changelog={changelog}
            repoId={repoId}
            changelogRequest={changelogRequest}
            onReset={resetApp}
          />
        )}
      </main>

      <Footer />
    </div>
  );
}

export default App;
