import ReactMarkdown from 'react-markdown';
import { ChangelogRequest } from '../types';

interface ChangelogResultProps {
  changelog: string;
  repoId: string;
  changelogRequest: ChangelogRequest;
  onReset: () => void;
}

const ChangelogResult = ({ changelog, repoId, changelogRequest, onReset }: ChangelogResultProps) => {
  return (
    <div className="step-card">
      <h2 className="text-2xl mb-6 text-gray-900">Generated Changelog</h2>
      <div className="changelog-result max-w-none">
        <div className="flex flex-col md:flex-row justify-between items-start mb-8 pb-6 border-b border-gray-200 gap-6">
          <div className="changelog-meta">
            <p className="mb-2 text-gray-600">
              <strong>Repository:</strong> {repoId}
            </p>
            <p className="mb-2 text-gray-600">
              <strong>Timeframe:</strong> {changelogRequest.since} to {changelogRequest.until || 'now'}
            </p>
            <p className="mb-2 text-gray-600">
              <strong>Style:</strong> {changelogRequest.style}
            </p>
            <p className="mb-2 text-gray-600">
              <strong>RAG Enhanced:</strong> {changelogRequest.use_rag ? 'Yes' : 'No'}
            </p>
          </div>
          <button onClick={onReset} className="btn btn-secondary">
            New Changelog
          </button>
        </div>
        
        <div className="bg-white border border-gray-200 rounded-lg p-8 overflow-x-auto max-h-screen overflow-y-auto">
          <div className="markdown-content text-gray-900 leading-relaxed max-w-none">
            <ReactMarkdown>
              {changelog}
            </ReactMarkdown>
          </div>
        </div>
      </div>
    </div>
  );
};

export default ChangelogResult;
