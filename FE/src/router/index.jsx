import { createBrowserRouter, Navigate } from "react-router-dom";

import MainLayout from "@/components/Layout/MainLayout";
import ProtectedRoute from "@/components/ProtectedRoute/ProtectedRoute";
import CaseDetailPage from "@/pages/CaseDetailPage/CaseDetailPage";
import CaseListPage from "@/pages/CaseListPage/CaseListPage";
import HomePage from "@/pages/HomePage/HomePage";
import LoginPage from "@/pages/LoginPage/LoginPage";
import NotFoundPage from "@/pages/NotFoundPage/NotFoundPage";
import UploadPage from "@/pages/UploadPage/UploadPage";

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
                    { path: "/home", element: <HomePage /> },
                    { path: "/upload", element: <UploadPage /> },
                    { path: "/cases", element: <CaseListPage /> },
                    { path: "/cases/:caseId", element: <CaseDetailPage /> },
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
