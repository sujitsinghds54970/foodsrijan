interface ImportMetaEnv {
  readonly MODE: string;
  readonly DEV: boolean;
  readonly VITE_API_BASE_URL?: string;
  readonly VITE_API_HEALTH_URL?: string;
  readonly VITE_WS_URL?: string;
  readonly REACT_APP_API_BASE_URL?: string;
  readonly REACT_APP_API_HEALTH_URL?: string;
  readonly REACT_APP_WS_URL?: string;
}

export const appEnv: ImportMetaEnv =
  (typeof import.meta !== 'undefined' && 'env' in import.meta
    ? (import.meta as unknown as { env: ImportMetaEnv }).env
    : {}) as ImportMetaEnv;

export const isDevelopment = appEnv.DEV || appEnv.MODE === 'development';
export const apiBaseUrl = appEnv.VITE_API_BASE_URL || appEnv.REACT_APP_API_BASE_URL;
export const apiHealthUrl = appEnv.VITE_API_HEALTH_URL || appEnv.REACT_APP_API_HEALTH_URL;
export const websocketUrl = appEnv.VITE_WS_URL || appEnv.REACT_APP_WS_URL;
