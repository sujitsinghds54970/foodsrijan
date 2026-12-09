import { api } from './api';

type JsonCreationOptions = Omit<PublicKeyCredentialCreationOptions, 'challenge' | 'user' | 'excludeCredentials'> & {
  challenge: string;
  user: Omit<PublicKeyCredentialUserEntity, 'id'> & { id: string };
  excludeCredentials?: Array<Omit<PublicKeyCredentialDescriptor, 'id'> & { id: string }>;
};

type JsonRequestOptions = Omit<PublicKeyCredentialRequestOptions, 'challenge' | 'allowCredentials'> & {
  challenge: string;
  allowCredentials?: Array<Omit<PublicKeyCredentialDescriptor, 'id'> & { id: string }>;
};

function decodeBase64Url(value: string): ArrayBuffer {
  const normalized = value.replace(/-/g, '+').replace(/_/g, '/');
  const binary = window.atob(normalized + '='.repeat((4 - (normalized.length % 4)) % 4));
  const bytes = new Uint8Array(binary.length);
  for (let index = 0; index < binary.length; index += 1) {
    bytes[index] = binary.charCodeAt(index);
  }
  return bytes.buffer;
}

function encodeBase64Url(value: ArrayBuffer): string {
  const bytes = new Uint8Array(value);
  let binary = '';
  bytes.forEach((byte) => { binary += String.fromCharCode(byte); });
  return window.btoa(binary).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/g, '');
}

function toCreationOptions(options: JsonCreationOptions): PublicKeyCredentialCreationOptions {
  return {
    ...options,
    challenge: decodeBase64Url(options.challenge),
    user: { ...options.user, id: decodeBase64Url(options.user.id) },
    authenticatorSelection: {
      ...options.authenticatorSelection,
      authenticatorAttachment: 'platform',
    },
    excludeCredentials: (options.excludeCredentials || []).map((credential) => ({
      ...credential,
      id: decodeBase64Url(credential.id),
    })),
  };
}

function toRequestOptions(options: JsonRequestOptions): PublicKeyCredentialRequestOptions {
  return {
    ...options,
    challenge: decodeBase64Url(options.challenge),
    allowCredentials: (options.allowCredentials || []).map((credential) => ({
      ...credential,
      id: decodeBase64Url(credential.id),
    })),
  };
}

export async function isPlatformAuthenticatorAvailable(): Promise<boolean> {
  if (
    !window.isSecureContext
    || !navigator.credentials?.create
    || typeof PublicKeyCredential === 'undefined'
  ) {
    return false;
  }

  const checkAvailability = PublicKeyCredential.isUserVerifyingPlatformAuthenticatorAvailable;
  if (typeof checkAvailability !== 'function') {
    return true;
  }
  return checkAvailability.call(PublicKeyCredential);
}

export async function registerBiometricCredential(deviceLabel?: string): Promise<void> {
  if (
    !window.isSecureContext
    || !navigator.credentials?.create
    || typeof PublicKeyCredential === 'undefined'
  ) {
    throw new Error('Biometric registration requires a supported browser on a secure connection.');
  }

  const begin = await api.post('/api/auth/webauthn/register/begin');
  const publicKeyOptions = begin.data?.publicKey as JsonCreationOptions | undefined;
  if (!publicKeyOptions?.challenge) {
    throw new Error('The server did not return WebAuthn registration options.');
  }

  const credential = await navigator.credentials.create({
    publicKey: toCreationOptions(publicKeyOptions),
  });
  if (!credential || !(credential instanceof PublicKeyCredential)) {
    throw new Error('The browser did not return a valid biometric credential.');
  }
  const response = credential.response as AuthenticatorAttestationResponse;

  await api.post('/api/auth/webauthn/register/complete', {
    challenge: publicKeyOptions.challenge,
    device_label: deviceLabel?.trim() || null,
    credential: {
      id: credential.id,
      rawId: encodeBase64Url(credential.rawId),
      type: credential.type,
      response: {
        attestationObject: encodeBase64Url(response.attestationObject),
        clientDataJSON: encodeBase64Url(response.clientDataJSON),
        transports: response.getTransports?.() || [],
      },
      clientExtensionResults: credential.getClientExtensionResults(),
    },
  });
}

async function postUnauthenticated(path: string, body: Record<string, unknown>) {
  const response = await fetch(`${window.location.origin}${path}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(payload.detail || 'Biometric login failed.');
  }
  return payload;
}

export async function authenticateWithBiometric(temporaryToken: string): Promise<string> {
  if (!window.isSecureContext || !navigator.credentials?.get) {
    throw new Error('Biometric login requires a supported browser on a secure connection.');
  }
  if (!temporaryToken) {
    throw new Error('Sign in with your password before using biometric verification.');
  }

  const begin = await postUnauthenticated('/api/auth/webauthn/login/begin', {
    temporary_token: temporaryToken,
  });
  const publicKeyOptions = begin.publicKey as JsonRequestOptions | undefined;
  if (!publicKeyOptions?.challenge) {
    throw new Error('The server did not return WebAuthn login options.');
  }

  const credential = await navigator.credentials.get({
    publicKey: toRequestOptions(publicKeyOptions),
  });
  if (!(credential instanceof PublicKeyCredential)) {
    throw new Error('The browser did not return a valid biometric assertion.');
  }
  const response = credential.response as AuthenticatorAssertionResponse;
  const completed = await postUnauthenticated('/api/auth/webauthn/login/complete', {
    temporary_token: temporaryToken,
    challenge: publicKeyOptions.challenge,
    credential: {
      id: credential.id,
      rawId: encodeBase64Url(credential.rawId),
      type: credential.type,
      response: {
        authenticatorData: encodeBase64Url(response.authenticatorData),
        clientDataJSON: encodeBase64Url(response.clientDataJSON),
        signature: encodeBase64Url(response.signature),
        userHandle: response.userHandle ? encodeBase64Url(response.userHandle) : null,
      },
      clientExtensionResults: credential.getClientExtensionResults(),
    },
  });

  if (typeof completed.access_token !== 'string' || !completed.access_token) {
    throw new Error('The server did not return an authenticated session.');
  }
  return completed.access_token;
}

export async function authenticatePasswordlesslyWithBiometric(username: string): Promise<string> {
  if (!window.isSecureContext || !navigator.credentials?.get) {
    throw new Error('Biometric login requires a supported browser on a secure connection.');
  }
  const normalizedUsername = username.trim();
  if (!normalizedUsername) {
    throw new Error('Enter your username before using biometric login.');
  }

  const begin = await postUnauthenticated('/api/auth/webauthn/passwordless/begin', {
    username: normalizedUsername,
  });
  const publicKeyOptions = begin.publicKey as JsonRequestOptions | undefined;
  if (!publicKeyOptions?.challenge) {
    throw new Error('The server did not return WebAuthn login options.');
  }

  const credential = await navigator.credentials.get({
    publicKey: toRequestOptions(publicKeyOptions),
  });
  if (!(credential instanceof PublicKeyCredential)) {
    throw new Error('The browser did not return a valid biometric assertion.');
  }
  const response = credential.response as AuthenticatorAssertionResponse;
  const completed = await postUnauthenticated('/api/auth/webauthn/login-verify', {
    username: normalizedUsername,
    challenge: publicKeyOptions.challenge,
    credential: {
      id: credential.id,
      rawId: encodeBase64Url(credential.rawId),
      type: credential.type,
      response: {
        authenticatorData: encodeBase64Url(response.authenticatorData),
        clientDataJSON: encodeBase64Url(response.clientDataJSON),
        signature: encodeBase64Url(response.signature),
        userHandle: response.userHandle ? encodeBase64Url(response.userHandle) : null,
      },
      clientExtensionResults: credential.getClientExtensionResults(),
    },
  });

  if (typeof completed.access_token !== 'string' || !completed.access_token) {
    throw new Error('The server did not return an authenticated session.');
  }
  return completed.access_token;
}
