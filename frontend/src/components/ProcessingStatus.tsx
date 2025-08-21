import { Loader } from 'lucide-react';
import { ProcessingStatus as ProcessingStatusType } from '../types';

interface ProcessingStatusProps {
  status: ProcessingStatusType | null;
}

const ProcessingStatus = ({ status }: ProcessingStatusProps) => {
  return (
    <div className="step-card">
      <h2 className="text-2xl mb-6 text-gray-900">Processing Repository</h2>
      <div className="flex items-start gap-6">
        <Loader className="icon spinning text-blue-600" />
        <div className="flex-1">
          <p className="mb-2">
            <strong>Status:</strong> {status?.status || 'Starting...'}
          </p>
          <p className="mb-2">
            <strong>Message:</strong> {status?.message || 'Initializing...'}
          </p>
          {status?.progress && (
            <div className="w-full h-2 bg-gray-200 rounded-full overflow-hidden mt-4">
              <div 
                className="h-full bg-blue-600 transition-all duration-300 ease-out" 
                style={{ width: `${status.progress}%` }}
              />
            </div>
          )}
        </div>
      </div>
    </div>
  );
};

export default ProcessingStatus;
