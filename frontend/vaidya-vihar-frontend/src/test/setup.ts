import { act } from 'react';
import { afterEach, vi } from 'vitest';

(globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
(globalThis as typeof globalThis & { jest: typeof vi }).jest = vi;

afterEach(() => {
  act(() => undefined);
});
