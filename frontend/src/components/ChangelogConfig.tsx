import { CheckCircle, FileText, Loader } from 'lucide-react';
import { ChangelogRequest } from '../types';

interface ChangelogConfigProps {
  changelogRequest: ChangelogRequest;
  setChangelogRequest: (request: ChangelogRequest) => void;
  isGenerating: boolean;
  onGenerate: () => void;
  onReset: () => void;
}

const ChangelogConfig = ({ 
  changelogRequest, 
  setChangelogRequest, 
  isGenerating, 
  onGenerate, 
  onReset 
}: ChangelogConfigProps) => {
  return (
    <div className="step-card">
      <h2 className="text-2xl mb-6 text-gray-900">Repository Ready!</h2>
      <div className="bg-green-50 border border-green-200 text-green-700 p-4 rounded-lg mb-8 flex items-center gap-2">
        <CheckCircle className="icon" />
        <p>Repository has been processed and is ready for changelog generation.</p>
      </div>
      
      <div className="changelog-config">
        <h3 className="text-xl mb-4 text-gray-900">Configure Changelog</h3>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6 mb-8">
          <div className="input-group">
            <label htmlFor="since">Start Date</label>
            <input
              id="since"
              type="date"
              value={changelogRequest.since}
              onChange={(e) => setChangelogRequest({ ...changelogRequest, since: e.target.value })}
            />
          </div>
          
          <div className="input-group">
            <label htmlFor="until">End Date (optional)</label>
            <input
              id="until"
              type="date"
              value={changelogRequest.until}
              onChange={(e) => setChangelogRequest({ ...changelogRequest, until: e.target.value })}
            />
          </div>
          
          <div className="input-group">
            <label htmlFor="style">Style</label>
            <select
              id="style"
              value={changelogRequest.style}
              onChange={(e) => setChangelogRequest({ 
                ...changelogRequest, 
                style: e.target.value as 'technical' | 'executive' | 'release_notes'
              })}
            >
              <option value="technical">Technical (for developers)</option>
              <option value="executive">Executive Summary</option>
              <option value="release_notes">Release Notes (for users)</option>
            </select>
          </div>
          
          <div className="input-group">
            <label htmlFor="max-commits">Max Commits</label>
            <input 
              id="max-commits"
              type="number"
              min="10"
              max="200"
              value={changelogRequest.max_commits}
              onChange={(e) => setChangelogRequest({ 
                ...changelogRequest, 
                max_commits: parseInt(e.target.value) 
              })}
            />
          </div>
        </div>

        <div className="mb-6">
          <label className="flex items-center gap-4 cursor-pointer font-medium text-gray-900 select-none hover:text-blue-600">
            <input
              type="checkbox"
              checked={changelogRequest.use_rag}
              onChange={(e) => setChangelogRequest({ 
                ...changelogRequest, 
                use_rag: e.target.checked 
              })}
              className="w-auto m-0 accent-blue-600 scale-125"
            />
            Use RAG Enhancement (include embedded code context)
          </label>
          <p className="mt-2 ml-8 text-sm text-gray-600 leading-relaxed">
            {changelogRequest.use_rag 
              ? "Will use embedded code chunks for enhanced context and better changelog quality" 
              : "Will use only git diffs - faster but less contextual"
            }
          </p>
        </div>
        
        <div className="flex gap-4 flex-wrap">
          <button 
            onClick={onGenerate} 
            disabled={isGenerating}
            className="btn btn-primary"
          >
            {isGenerating ? (
              <>
                <Loader className="icon spinning" />
                Generating...
              </>
            ) : (
              <>
                <FileText className="icon" />
                Generate Changelog
              </>
            )}
          </button>
          
          <button onClick={onReset} className="btn btn-secondary">
            Start Over
          </button>
        </div>
      </div>
    </div>
  );
};

export default ChangelogConfig;
