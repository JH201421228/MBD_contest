import { createBrowserRouter, Navigate } from "react-router-dom";

import MainLayout from "@/components/Layout/MainLayout";
import ProtectedRoute from "@/components/ProtectedRoute/ProtectedRoute";
import CaseDetailPage from "@/pages/CaseDetailPage/CaseDetailPage";
import CaseListPage from "@/pages/CaseListPage/CaseListPage";
import EvidencePage from "@/pages/EvidencePage/EvidencePage";
import HistoryPage from "@/pages/HistoryPage/HistoryPage";
import HomePage from "@/pages/HomePage/HomePage";
import InterpretationPage from "@/pages/InterpretationPage/InterpretationPage";
import LoginPage from "@/pages/LoginPage/LoginPage";
import NotFoundPage from "@/pages/NotFoundPage/NotFoundPage";
import QualityPage from "@/pages/QualityPage/QualityPage";
import ReportPage from "@/pages/ReportPage/ReportPage";
import ResultsPage from "@/pages/ResultsPage/ResultsPage";
import SegmentationPage from "@/pages/SegmentationPage/SegmentationPage";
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
                    // 파이프라인 단계는 Case에 종속된다.
                    { path: "/cases/:caseId/quality", element: <QualityPage /> },
                    { path: "/cases/:caseId/segmentation", element: <SegmentationPage /> },
                    { path: "/cases/:caseId/interpretation", element: <InterpretationPage /> },
                    { path: "/cases/:caseId/results", element: <ResultsPage /> },
                    { path: "/cases/:caseId/evidence", element: <EvidencePage /> },
                    { path: "/cases/:caseId/report", element: <ReportPage /> },
                    { path: "/history", element: <HistoryPage /> },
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
