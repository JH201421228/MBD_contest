import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import { fileURLToPath, URL } from "node:url";

export default defineConfig({
    plugins: [react()],
    resolve: {
        alias: {
            "@": fileURLToPath(new URL("./src", import.meta.url)),
        },
    },
    build: {
        rollupOptions: {
            output: {
                // Firebase SDK가 커서 단일 번들이 500kB를 넘는다.
                // 자주 바뀌지 않는 의존성을 분리해 캐시 효율을 높인다.
                manualChunks: {
                    firebase: ["firebase/app", "firebase/auth", "firebase/storage"],
                    vendor: ["react", "react-dom", "react-router-dom", "@tanstack/react-query"],
                },
            },
        },
    },
});
