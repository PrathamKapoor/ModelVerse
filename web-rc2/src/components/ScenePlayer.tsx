import { useEffect, useRef, useState } from "react";
import { Play, Pause } from "lucide-react";
import type { SceneManifestItem } from "../types/modelverse";

interface ScenePlayerProps {
  scene: SceneManifestItem;
  priority?: boolean;
  className?: string;
}

export function ScenePlayer({ scene, priority = false, className = "" }: ScenePlayerProps) {
  const containerRef = useRef<HTMLElement | null>(null);
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const [reducedMotion, setReducedMotion] = useState<boolean>(() => {
    if (typeof window === "undefined" || !window.matchMedia) return false;
    return window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  });
  const [userPaused, setUserPaused] = useState(false);
  const [inView, setInView] = useState(priority);
  const [docHidden, setDocHidden] = useState(false);
  const [playing, setPlaying] = useState(false);
  const [mediaFailed, setMediaFailed] = useState(false);
  const [posterFailed, setPosterFailed] = useState(false);

  useEffect(() => {
    setMediaFailed(false);
    setPosterFailed(false);
    setUserPaused(false);
  }, [scene.id]);

  useEffect(() => {
    const mq = window.matchMedia("(prefers-reduced-motion: reduce)");
    const onChange = (e: MediaQueryListEvent) => setReducedMotion(e.matches);
    mq.addEventListener("change", onChange);
    return () => mq.removeEventListener("change", onChange);
  }, []);

  useEffect(() => {
    const onVis = () => setDocHidden(document.hidden);
    document.addEventListener("visibilitychange", onVis);
    return () => document.removeEventListener("visibilitychange", onVis);
  }, []);

  useEffect(() => {
    const el = containerRef.current;
    if (!el || typeof IntersectionObserver === "undefined") {
      setInView(true);
      return;
    }
    const obs = new IntersectionObserver(
      (entries) => {
        for (const entry of entries) {
          setInView(entry.isIntersecting);
        }
      },
      { threshold: 0.2 }
    );
    obs.observe(el);
    return () => obs.disconnect();
  }, []);

  useEffect(() => {
    const video = videoRef.current;
    if (!video || mediaFailed) return;
    const shouldPlay = inView && !docHidden && !userPaused && !reducedMotion;
    if (shouldPlay) {
      const p = video.play();
      if (p && typeof p.then === "function") {
        p.then(() => setPlaying(true)).catch(() => {
          setPlaying(false);
        });
      }
    } else {
      video.pause();
      setPlaying(false);
    }
  }, [inView, docHidden, userPaused, reducedMotion, mediaFailed, scene.id]);

  const togglePlay = () => {
    const video = videoRef.current;
    if (!video || mediaFailed) return;
    if (video.paused) {
      setUserPaused(false);
      setReducedMotion(false);
      video.play().then(() => setPlaying(true)).catch(() => setPlaying(false));
    } else {
      setUserPaused(true);
      video.pause();
      setPlaying(false);
    }
  };

  return (
    <figure className={`scene-frame ${className}`.trim()} ref={containerRef} aria-label={scene.altDescription}>
      <div className="scene-media">
        {!mediaFailed ? (
          <video
            key={scene.id}
            ref={videoRef}
            width={scene.width}
            height={scene.height}
            poster={posterFailed ? undefined : scene.poster}
            muted
            loop
            playsInline
            preload={priority ? "auto" : "metadata"}
            aria-label={scene.altDescription}
            onPlay={() => setPlaying(true)}
            onPause={() => setPlaying(false)}
            onError={() => setMediaFailed(true)}
          >
            <source src={scene.webm} type="video/webm" />
            <source src={scene.mp4} type="video/mp4" onError={() => setMediaFailed(true)} />
          </video>
        ) : !posterFailed ? (
          <img
            src={scene.poster}
            width={scene.width}
            height={scene.height}
            alt={scene.altDescription}
            onError={() => setPosterFailed(true)}
          />
        ) : (
          <div className="scene-fallback" role="img" aria-label={scene.altDescription}>
            {scene.altDescription}
          </div>
        )}
      </div>
      <figcaption className="scene-controls">
        <span className="scene-caption">{scene.caption}</span>
        {!mediaFailed && (
          <button
            type="button"
            className="scene-toggle"
            onClick={togglePlay}
            aria-pressed={playing}
            aria-label={playing ? `Pause ${scene.title} animation` : `Play ${scene.title} animation`}
          >
            {playing ? <Pause size={12} aria-hidden="true" /> : <Play size={12} aria-hidden="true" />}
            <span>{playing ? "Pause" : "Play"}</span>
          </button>
        )}
      </figcaption>
    </figure>
  );
}
