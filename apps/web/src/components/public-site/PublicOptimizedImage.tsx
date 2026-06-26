import { publicAssetUrl } from "../../lib/public-site";

export const PUBLIC_IMAGE_SIZE_HINTS = {
  logo: "56px",
  hero: "(min-width: 1024px) 33vw, 100vw",
  galleryCard: "(min-width: 1024px) 33vw, (min-width: 640px) 50vw, 100vw",
  galleryStrip: "(min-width: 1024px) 25vw, (min-width: 640px) 50vw, 100vw",
} as const;

interface PublicOptimizedImageProps {
  src: string;
  alt: string;
  className?: string;
  width?: number;
  height?: number;
  sizes?: string;
  srcSet?: string;
  priority?: boolean;
}

export function PublicOptimizedImage({
  src,
  alt,
  className,
  width,
  height,
  sizes = "100vw",
  srcSet,
  priority = false,
}: PublicOptimizedImageProps) {
  const loading = priority ? "eager" : "lazy";
  const decoding = priority ? "sync" : "async";
  const fetchPriority = priority ? "high" : "auto";

  return (
    <img
      src={publicAssetUrl(src)}
      alt={alt}
      className={className}
      width={width}
      height={height}
      sizes={sizes}
      srcSet={srcSet}
      loading={loading}
      decoding={decoding}
      fetchPriority={fetchPriority}
    />
  );
}
