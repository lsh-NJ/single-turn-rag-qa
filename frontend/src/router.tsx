import { Navigate, createBrowserRouter } from 'react-router-dom'

import { AppLayout } from './components/AppLayout'
import { ProtectedRoute } from './components/ProtectedRoute'
import { DocumentsPage } from './pages/DocumentsPage'
import { LoginPage } from './pages/LoginPage'
import { QueryPage } from './pages/QueryPage'
import { RegisterPage } from './pages/RegisterPage'
import { NotFoundPage } from './pages/NotFoundPage'

/** 路由表：业务页全部挂在受保护路由下。 */
export function createAppRouter() {
  return createBrowserRouter([
    { path: '/login', element: <LoginPage /> },
    { path: '/register', element: <RegisterPage /> },
    {
      path: '/',
      element: (
        <ProtectedRoute>
          <AppLayout />
        </ProtectedRoute>
      ),
      children: [
        { index: true, element: <Navigate to="/query" replace /> },
        { path: 'documents', element: <DocumentsPage /> },
        { path: 'query', element: <QueryPage /> },
      ],
    },
    { path: '*', element: <NotFoundPage /> },
  ])
}
