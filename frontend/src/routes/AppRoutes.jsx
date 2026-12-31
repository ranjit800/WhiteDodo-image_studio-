import { Suspense, lazy } from "react"
import { Navigate, Route, Routes, useLocation } from "react-router-dom"
import AppShell from "../components/layout/AppShell"
import AdminShell from "../components/layout/AdminShell"
import QcShell from "../components/layout/QcShell"
import ProtectedRoute from "./ProtectedRoute"
import RoleRoute from "./RoleRoute"
import HomeGate from "../pages/HomeGate"
import NotFoundPage from "../pages/NotFoundPage"
import LoginPage from "../features/auth/pages/LoginPage"

// Pages load on demand, so each role downloads only the screens it opens instead of one
// bundle with every role's code. The shells show a loading line while a page loads
// (Suspense around their <Outlet />).
const UsersPage = lazy(() => import("../features/admin/pages/UsersPage"))
const ClientsPage = lazy(() => import("../features/admin/pages/ClientsPage"))
const ClientDetailPage = lazy(() => import("../features/admin/pages/ClientDetailPage"))
const CostDashboardPage = lazy(() => import("../features/admin/pages/CostDashboardPage"))
const AnalyticsPage = lazy(() => import("../features/analytics/pages/AnalyticsPage"))
const AnalyticsOverviewTab = lazy(() => import("../features/analytics/pages/OverviewTab"))
const AnalyticsEmployeesTab = lazy(() => import("../features/analytics/pages/EmployeesTab"))
const AnalyticsEmployeeDetailPage = lazy(() => import("../features/analytics/pages/EmployeeDetailPage"))
const AnalyticsUpcomingTab = lazy(() => import("../features/analytics/pages/UpcomingTab"))
const QuickViewPage = lazy(() => import("../features/admin/pages/QuickViewPage"))
const OperationsPage = lazy(() => import("../features/admin/pages/OperationsPage"))
const LivePage = lazy(() => import("../features/admin/pages/LivePage"))
const AuditLogPage = lazy(() => import("../features/admin/pages/AuditLogPage"))
const ReportsPage = lazy(() => import("../features/admin/pages/ReportsPage"))
const ProjectsListPage = lazy(() => import("../features/projects/pages/ProjectsListPage"))
const BrandsPage = lazy(() => import("../features/projects/pages/BrandsPage"))
const LotStatusPage = lazy(() => import("../features/lotStatus/pages/LotStatusPage"))
const CreateProjectPage = lazy(() => import("../features/projects/pages/CreateProjectPage"))
const ProjectWorkspacePage = lazy(() => import("../features/projects/pages/ProjectWorkspacePage"))
const ProjectBriefPage = lazy(() => import("../features/projects/pages/ProjectBriefPage"))
const ProjectActivityPage = lazy(() => import("../features/projects/pages/ProjectActivityPage"))
const SectionsPage = lazy(() => import("../features/sections/pages/SectionsPage"))
const PromptComposerPage = lazy(() => import("../features/prompts/pages/PromptComposerPage"))
const BatchPage = lazy(() => import("../features/batch/pages/BatchPage"))
const MyTasksPage = lazy(() => import("../features/tasks/pages/MyTasksPage"))
const EmployeeTaskWorkspacePage = lazy(() => import("../features/tasks/pages/EmployeeTaskWorkspacePage"))
const AssignmentLotDetailPage = lazy(() => import("../features/tasks/pages/AssignmentLotDetailPage"))
const WorkLotPage = lazy(() => import("../features/tasks/pages/WorkLotPage"))
const QcQueuePage = lazy(() => import("../features/qc/pages/QcQueuePage"))
const QcWorkLotPage = lazy(() => import("../features/qc/pages/QcWorkLotPage"))
const QcTaskReviewPage = lazy(() => import("../features/qc/pages/QcTaskReviewPage"))
const QcSettingsPage = lazy(() => import("../features/qc/pages/QcSettingsPage"))
const QcMetricPresetsPage = lazy(() => import("../features/qc/pages/QcMetricPresetsPage"))
const QcCreateOwnPage = lazy(() => import("../features/qc/pages/QcCreateOwnPage"))
const QcCreateOwnBatchPage = lazy(() => import("../features/qc/pages/QcCreateOwnBatchPage"))
const QcCreateOwnComparePage = lazy(() => import("../features/qc/pages/QcCreateOwnComparePage"))
const NewQcBatchesPage = lazy(() => import("../features/newQc/pages/NewQcBatchesPage"))
const NewQcPage = lazy(() => import("../features/newQc/pages/NewQcPage"))
const NewQcSkuPage = lazy(() => import("../features/newQc/pages/NewQcSkuPage"))
const NewQcComparePage = lazy(() => import("../features/newQc/pages/NewQcComparePage"))
const QcV2HomePage = lazy(() => import("../features/qcV2/pages/QcV2HomePage"))
const QcV2RunPage = lazy(() => import("../features/qcV2/pages/QcV2RunPage"))
const QcV2SkuPage = lazy(() => import("../features/qcV2/pages/QcV2SkuPage"))
const BackgroundsPage = lazy(() => import("../features/backgrounds/pages/BackgroundsPage"))
const LotSetupsPage = lazy(() => import("../features/projects/pages/LotSetupsPage"))
const LotSetupWorkspacePage = lazy(() => import("../features/projects/pages/LotSetupWorkspacePage"))
const LotSetupEnginePage = lazy(() => import("../features/projects/pages/LotSetupEnginePage"))

// Into Analytics' first tab, keeping any filters already in the URL.
function AnalyticsRedirect() {
  const { search } = useLocation()
  return <Navigate to={{ pathname: "/admin/analytics/overview", search }} replace />
}

export default function AppRoutes() {
  return (
    <Suspense fallback={null}>
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route path="/" element={<HomeGate />} />

        <Route element={<ProtectedRoute><AdminShell /></ProtectedRoute>}>
          <Route
            path="/admin/users"
            element={<RoleRoute roles={["super_admin"]}><UsersPage /></RoleRoute>}
          />
          <Route
            path="/admin/clients"
            element={<RoleRoute roles={["super_admin"]}><ClientsPage /></RoleRoute>}
          />
          <Route
            path="/admin/clients/:clientId"
            element={<RoleRoute roles={["super_admin"]}><ClientDetailPage /></RoleRoute>}
          />
          <Route
            path="/admin/costs"
            element={<RoleRoute roles={["super_admin"]}><CostDashboardPage /></RoleRoute>}
          />
          <Route
            path="/admin/analytics"
            element={<RoleRoute roles={["super_admin"]}><AnalyticsPage /></RoleRoute>}
          >
            <Route index element={<AnalyticsRedirect />} />
            <Route path="overview" element={<AnalyticsOverviewTab />} />
            <Route path="employees" element={<AnalyticsEmployeesTab />} />
            <Route path="employees/:employeeId" element={<AnalyticsEmployeeDetailPage />} />
            <Route path="qc" element={<AnalyticsUpcomingTab section="qc" />} />
            <Route path="team-leaders" element={<AnalyticsUpcomingTab section="team-leaders" />} />
            <Route path="clients" element={<AnalyticsUpcomingTab section="clients" />} />
            <Route path="brands" element={<AnalyticsUpcomingTab section="brands" />} />
            <Route path="*" element={<AnalyticsRedirect />} />
          </Route>
          {/* Performance became Analytics; old links and bookmarks still land there. */}
          <Route path="/admin/performance" element={<AnalyticsRedirect />} />
          <Route
            path="/admin/quick-view"
            element={<RoleRoute roles={["super_admin"]}><QuickViewPage /></RoleRoute>}
          />
          <Route
            path="/admin/operations"
            element={<RoleRoute roles={["super_admin"]}><OperationsPage /></RoleRoute>}
          />
          <Route
            path="/admin/live"
            element={<RoleRoute roles={["super_admin"]}><LivePage /></RoleRoute>}
          />
          <Route
            path="/admin/audit"
            element={<RoleRoute roles={["super_admin"]}><AuditLogPage /></RoleRoute>}
          />
          <Route
            path="/admin/reports"
            element={<RoleRoute roles={["super_admin"]}><ReportsPage /></RoleRoute>}
          />
        </Route>

        <Route element={<ProtectedRoute><QcShell /></ProtectedRoute>}>
          <Route path="/qc" element={<RoleRoute roles={["qc"]}><QcQueuePage /></RoleRoute>} />
          <Route path="/qc/create-own" element={<RoleRoute roles={["qc"]}><QcCreateOwnPage /></RoleRoute>} />
          <Route path="/qc/create-own/:batchId" element={<RoleRoute roles={["qc"]}><QcCreateOwnBatchPage /></RoleRoute>} />
          <Route path="/qc/create-own/:batchId/tasks/:taskId/compare" element={<RoleRoute roles={["qc"]}><QcCreateOwnComparePage /></RoleRoute>} />
          <Route path="/qc/new-flow" element={<RoleRoute roles={["qc"]}><NewQcBatchesPage /></RoleRoute>} />
          <Route path="/qc/new-flow/batches/:batchId" element={<RoleRoute roles={["qc"]}><NewQcPage /></RoleRoute>} />
          <Route path="/qc/new-flow/batches/:batchId/skus/:skuId" element={<RoleRoute roles={["qc"]}><NewQcSkuPage /></RoleRoute>} />
          <Route path="/qc/new-flow/batches/:batchId/skus/:skuId/compare" element={<RoleRoute roles={["qc"]}><NewQcComparePage /></RoleRoute>} />
          <Route path="/qc/v2" element={<RoleRoute roles={["qc"]}><QcV2HomePage /></RoleRoute>} />
          <Route path="/qc/v2/runs/:runId" element={<RoleRoute roles={["qc"]}><QcV2RunPage /></RoleRoute>} />
          <Route path="/qc/v2/runs/:runId/skus/:skuId" element={<RoleRoute roles={["qc"]}><QcV2SkuPage /></RoleRoute>} />
          <Route path="/qc/presets" element={<RoleRoute roles={["qc"]}><QcMetricPresetsPage /></RoleRoute>} />
          <Route path="/qc/settings" element={<RoleRoute roles={["qc"]}><QcSettingsPage /></RoleRoute>} />
          <Route path="/qc/work-lots/:workLotId" element={<RoleRoute roles={["qc"]}><QcWorkLotPage /></RoleRoute>} />
          <Route path="/qc/tasks/:taskId" element={<RoleRoute roles={["qc"]}><QcTaskReviewPage /></RoleRoute>} />
        </Route>

        <Route element={<ProtectedRoute><AppShell /></ProtectedRoute>}>
          <Route
            path="/projects"
            element={<RoleRoute roles={["team_leader"]}><ProjectsListPage /></RoleRoute>}
          />
          <Route
            path="/brands"
            element={<RoleRoute roles={["team_leader"]}><BrandsPage /></RoleRoute>}
          />
          <Route
            path="/status"
            element={<RoleRoute roles={["team_leader"]}><LotStatusPage /></RoleRoute>}
          />
          <Route
            path="/projects/new"
            element={<RoleRoute roles={["team_leader"]}><CreateProjectPage /></RoleRoute>}
          />
          <Route
            path="/projects/:projectId"
            element={<RoleRoute roles={["team_leader"]}><ProjectWorkspacePage /></RoleRoute>}
          >
            <Route path="brief" element={<ProjectBriefPage />} />
            <Route path="sections" element={<SectionsPage />} />
            <Route path="prompt" element={<PromptComposerPage />} />
            <Route path="backgrounds" element={<BackgroundsPage />} />
            <Route path="setups" element={<LotSetupsPage />} />
            {/* A Lot Setup is edited with the project's own setup screens. */}
            <Route path="setups/:setupId" element={<LotSetupWorkspacePage />}>
              <Route index element={<Navigate to="sections" replace />} />
              <Route path="sections" element={<SectionsPage />} />
              <Route path="prompt" element={<PromptComposerPage />} />
              <Route path="backgrounds" element={<BackgroundsPage />} />
              <Route path="engine" element={<LotSetupEnginePage />} />
            </Route>
            <Route path="batch" element={<BatchPage />} />
            <Route path="activity" element={<ProjectActivityPage />} />
          </Route>

          <Route
            path="/tasks"
            element={<RoleRoute roles={["employee"]}><MyTasksPage /></RoleRoute>}
          />
          <Route
            path="/tasks/:taskId"
            element={<RoleRoute roles={["employee"]}><EmployeeTaskWorkspacePage /></RoleRoute>}
          />
          <Route
            path="/assignment-lots/:lotId"
            element={<RoleRoute roles={["employee"]}><AssignmentLotDetailPage /></RoleRoute>}
          />
          <Route
            path="/work-lots/:workLotId"
            element={<RoleRoute roles={["employee", "team_leader"]}><WorkLotPage /></RoleRoute>}
          />

        </Route>

        <Route path="/404" element={<NotFoundPage />} />
        <Route path="*" element={<Navigate to="/404" replace />} />
      </Routes>
    </Suspense>
  )
}
