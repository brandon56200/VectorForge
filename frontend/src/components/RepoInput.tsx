import { GitBranch } from 'lucide-react';

interface RepoInputProps {
  repoUrl: string;
  setRepoUrl: (url: string) => void;
  forceUpdate: boolean;
  setForceUpdate: (force: boolean) => void;
  onSubmit: (e: React.FormEvent) => void;
}

const RepoInput = ({ 
  repoUrl, 
  setRepoUrl, 
  forceUpdate, 
  setForceUpdate, 
  onSubmit 
}: RepoInputProps) => {
  return (
    <div className="step-card">
      <h2 className="text-2xl mb-6 text-gray-900">Submit Repository</h2>
      <form onSubmit={onSubmit} className="max-w-lg">
        <div className="input-group">
          <label htmlFor="repo-url">GitHub Repository URL</label>
          <input
            id="repo-url"
            type="url"
            value={repoUrl}
            onChange={(e) => setRepoUrl(e.target.value)}
            placeholder="https://github.com/owner/repo"
            required
          />
        </div>
        
        <div className="mb-6">
          <label className="flex items-center gap-4 cursor-pointer font-medium text-gray-900 select-none hover:text-blue-600">
            <input
              type="checkbox"
              checked={forceUpdate}
              onChange={(e) => setForceUpdate(e.target.checked)}
              className="w-auto m-0 accent-blue-600 scale-125"
            />
            Force Update (re-process even if already exists)
          </label>
        </div>
        
        <button type="submit" className="btn btn-primary">
          <GitBranch className="icon" />
          {forceUpdate ? 'Re-process Repository' : 'Process Repository'}
        </button>
      </form>
    </div>
  );
};

export default RepoInput;
