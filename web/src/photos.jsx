import React, { useEffect, useState } from 'react';

// Photos are links to images hosted elsewhere. This mirrors the server's rule
// (api/photos.py): an absolute https link to a named host, with no spaces,
// control characters, username or password.
export function isPhotoLink(value) {
  if (!/^https:\/\//i.test(value) || /[\s\u0000-\u001f\u007f]/.test(value)) return false;
  try {
    const url = new URL(value);
    return url.protocol === 'https:' && Boolean(url.hostname) && !url.username && !url.password;
  } catch {
    return false;
  }
}

// A link that stops working shouldn't leave a broken-image icon behind. An
// inline style, unlike the hidden attribute, can't be overridden by a
// stylesheet's display rule.
export function hideOnError(event) {
  (event.currentTarget.closest('[data-photo]') ?? event.currentTarget).style.display = 'none';
}

export function useDebounced(value, delay = 500) {
  const [settled, setSettled] = useState(value);
  useEffect(() => {
    const timer = setTimeout(() => setSettled(value), delay);
    return () => clearTimeout(timer);
  }, [value, delay]);
  return settled;
}

// Preview for a photo link field. It waits until typing pauses, so a half-typed
// address is never requested, and says so when the link isn't an image.
export function PhotoPreview({ url, className, messageClassName }) {
  const settled = useDebounced(url.trim());
  const [failed, setFailed] = useState(null);
  if (!isPhotoLink(settled)) return null;
  if (failed === settled) {
    return <p className={messageClassName} role="status">
      That link didn’t load as an image. Use a direct link to an image file.
    </p>;
  }
  return <img key={settled} className={className} src={settled} alt="Photo preview"
    referrerPolicy="no-referrer" onError={() => setFailed(settled)} />;
}
