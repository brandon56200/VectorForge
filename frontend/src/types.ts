export interface ProcessingStatus {
  task_id: string;
  status: string;
  progress: number;
  message: string;
  result?: {
    repo_id: string;
    status: string;
    repo_info: any;
    stats: any;
  };
  error?: string;
}

export interface ChangelogRequest {
  since: string;
  until: string;
  max_commits: number;
  style: 'technical' | 'executive' | 'release_notes';
  use_rag: boolean;
}

export interface ChangelogResponse {
  changelog: string;
  commit_count: number;
  timeframe: string;
  style: string;
  repo_id: string;
  used_rag: boolean;
  prompt_file: string;
}

export type AppStep = 'input' | 'processing' | 'ready' | 'changelog';
