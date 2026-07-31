import { createBrowserRouter, Navigate } from "react-router-dom";

import MainLayout from "@/components/Layout/MainLayout";
import ProtectedRoute from "@/components/ProtectedRoute/ProtectedRoute";
import HomePage from "@/pages/HomePage/HomePage";
import LoginPage from "@/pages/LoginPage/LoginPage";
import NotFoundPage from "@/pages/NotFoundPage/NotFoundPage";

const router = createBrowserRouter([
    {
        path: "/",
        element: <Navigate to="/home" replace />,
    },
    {
        path: "/login",
        element: <LoginPage />,
    },
    // 보호된 라우트 (로그인 필수)
    {
        element: <ProtectedRoute />,
        children: [
            {
                element: <MainLayout />,
                children: [
                    {
                        path: "/home",
                        element: <HomePage />,
                    },
                ],
            },
        ],
    },
    {
        path: "*",
        element: <NotFoundPage />,
    },
]);

export default router;
