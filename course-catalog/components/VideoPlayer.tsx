"use client";

import { useState } from "react";

export default function VideoPlayer({
  src,
  lessonId,
}: {
  src: string;
  lessonId: number;
}) {
  const [error, setError] = useState(false);

  return (
    <div className="mt-4 rounded-xl overflow-hidden bg-black aspect-video">
      {error ? (
        <div className="flex items-center justify-center h-full text-white text-sm p-4 text-center">
          Не удалось загрузить видео. Проверьте соединение или доступ к уроку.
        </div>
      ) : (
        <video
          controls
          preload="metadata"
          className="w-full h-full"
          onError={() => setError(true)}
        >
          <source src={src} />
          Ваш браузер не поддерживает видео.
        </video>
      )}
    </div>
  );
}
