"use client";
import React, { useState, useEffect } from "react";

type IDInfo = {
  id: string | null;
  info: {
    per: string;
    name: string;
    Depat: string;
    role: string;
  } | null;
};

export default function Home() {
  const [idInfo, setIdInfo] = useState<IDInfo>({ id: null, info: null });
  const [frame, setFrame] = useState<string | null>(null);

  // Fetch ID scan info every second
  useEffect(() => {
    const iv = setInterval(async () => {
      try {
        const res = await fetch("http://localhost:8000/id-scan");
        const data = await res.json();
        setIdInfo(data);
      } catch (e) {
        console.error("Failed to fetch ID scan:", e);
      }
    }, 1000);
    return () => clearInterval(iv);
  }, []);

  // Fetch video frame every 50ms (~20 FPS)
  useEffect(() => {
    const iv = setInterval(async () => {
      try {
        const res = await fetch("http://localhost:8000/video-stream");
        const data = await res.json();
        if (data.frame) setFrame(`data:image/jpeg;base64,${data.frame}`);
      } catch (e) {
        console.error("Failed to fetch video frame:", e);
      }
    }, 50);
    return () => clearInterval(iv);
  }, []);

  return (
    <div className="min-h-screen bg-gray-100 p-6">
      <h1 className="text-3xl font-bold mb-6 text-center text-teal-700">
        APSIT Smart Gate Dashboard
      </h1>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        {/* Live Camera Feed */}
        <div className="rounded-2xl overflow-hidden border shadow-lg bg-white">
          <h2 className="p-3 font-semibold bg-gradient-to-r from-teal-500 to-cyan-400 text-white">
            Live Camera Feed
          </h2>
          <div className="relative">
            {frame ? (
              <img
                src={frame}
                className="w-full h-96 object-cover"
                alt="Live feed"
              />
            ) : (
              <p className="text-center py-20 text-gray-500">
                Waiting for camera...
              </p>
            )}

            {idInfo.id && (
              <div className="absolute bottom-4 left-4 bg-white/90 p-3 rounded-lg shadow-md text-black">
                <p className="text-sm font-semibold text-teal-700">
                  ID: {idInfo.id}
                </p>
                <p className="text-xs">Name: {idInfo.info?.name}</p>
                <p className="text-xs">Dept: {idInfo.info?.Depat}</p>
                <p className="text-xs">Role: {idInfo.info?.role}</p>
                <p className="text-xs">
                  Permission:{" "}
                  <span
                    className={
                      idInfo.info?.per === "yes"
                        ? "text-green-600 font-semibold"
                        : "text-red-600 font-semibold"
                    }
                  >
                    {idInfo.info?.per?.toUpperCase()}
                  </span>
                </p>
              </div>
            )}
          </div>
        </div>

        {/* ID Scan Info Card */}
        <div className="rounded-2xl border shadow-lg p-6 bg-white flex flex-col justify-center">
          <h2 className="text-xl font-semibold mb-4 text-teal-600">
            Latest ID Scan
          </h2>
          {idInfo.id ? (
            <div className="space-y-2 text-black">
              <p>
                <strong>ID:</strong> {idInfo.id}
              </p>
              <p>
                <strong>Name:</strong> {idInfo.info?.name}
              </p>
              <p>
                <strong>Department:</strong> {idInfo.info?.Depat}
              </p>
              <p>
                <strong>Role:</strong> {idInfo.info?.role}
              </p>
              <p>
                <strong>Permission:</strong>{" "}
                <span
                  className={
                    idInfo.info?.per === "yes"
                      ? "text-green-600 font-semibold"
                      : "text-red-600 font-semibold"
                  }
                >
                  {idInfo.info?.per?.toUpperCase()}
                </span>
              </p>
            </div>
          ) : (
            <p className="text-gray-500">No ID detected yet.</p>
          )}
        </div>
      </div>
    </div>
  );
}
