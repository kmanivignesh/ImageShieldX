export type ImageShareResult = 'shared' | 'downloaded' | 'cancelled';

export const downloadImage = async (imageUrl: string, filename: string): Promise<void> => {
  const response = await fetch(imageUrl, { credentials: 'same-origin' });
  if (!response.ok) {
    throw new Error('Could not load the image for download. Please try again.');
  }

  const image = await response.blob();
  const downloadUrl = URL.createObjectURL(image);
  const link = document.createElement('a');
  link.href = downloadUrl;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.setTimeout(() => URL.revokeObjectURL(downloadUrl), 1000);
};

export const shareImage = async (imageUrl: string, filename: string): Promise<ImageShareResult> => {
  const response = await fetch(imageUrl, { credentials: 'same-origin' });
  if (!response.ok) {
    throw new Error('Could not load the image for sharing. Please try again.');
  }

  const image = await response.blob();
  const file = new File([image], filename, { type: image.type || 'application/octet-stream' });

  if (navigator.share && navigator.canShare?.({ files: [file] })) {
    try {
      await navigator.share({ files: [file], title: filename });
      return 'shared';
    } catch (error) {
      if (error instanceof DOMException && error.name === 'AbortError') return 'cancelled';
      throw error;
    }
  }

  const downloadUrl = URL.createObjectURL(image);
  const link = document.createElement('a');
  link.href = downloadUrl;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.setTimeout(() => URL.revokeObjectURL(downloadUrl), 1000);
  return 'downloaded';
};
