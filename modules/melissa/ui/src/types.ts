export interface ParamSpec {
  name: string;
  in: string;
  required: boolean;
  is_auth: boolean;
  type: string;
  enum?: (string | number | boolean)[];
  default?: unknown;
  description?: string;
}

export interface OperationSpec {
  id: string;
  operation_id: string;
  method: string;
  path: string;
  server_url: string;
  summary: string;
  description: string;
  tags: string[];
  has_body: boolean;
  request_body_schema?: unknown;
  request_body_example?: unknown;
  response_schema?: unknown;
  parameters: ParamSpec[];
}

export interface APISpec {
  slug: string;
  title: string;
  category: string;
  description: string;
  default_server_url: string;
  servers: string[];
  openapi_url: string;
  docs_url: string;
  spec_uri?: string;
  operation_count: number;
  operations: OperationSpec[];
}

export interface CatalogResponse {
  source_repo: string;
  api_count: number;
  operation_count: number;
  license_configured: boolean;
  apis: APISpec[];
}

export interface CommandSpec {
  command: string;
  category: string;
  description: string;
  action: string;
  api_slug?: string;
}

export interface ExecuteResponse {
  operation_id: string;
  api_slug: string;
  method: string;
  preview_url: string;
  dry_run: boolean;
  license_configured: boolean;
  status_code?: number;
  latency_ms?: number;
  result_codes?: string[];
  data?: unknown;
  raw_body?: string;
  error?: string;
}

export interface HistoryEntry {
  id: string;
  timestamp: string;
  operation_id: string;
  api_slug: string;
  method: string;
  dry_run: boolean;
  status_code?: number;
  result_codes?: string[];
  params: Record<string, string>;
  bodyText: string;
  response: ExecuteResponse;
}
