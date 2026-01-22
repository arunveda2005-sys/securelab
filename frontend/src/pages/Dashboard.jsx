import React, { useState, useEffect } from 'react'
import { useAuth } from '../contexts/AuthContext'
import { FileText, Activity, AlertTriangle, TrendingUp } from 'lucide-react'
import axios from 'axios'

const Dashboard = () => {
    const { user } = useAuth()
    const [stats, setStats] = useState({
        totalReports: 0,
        recentReports: [],
        notifications: []
    })
    const [loading, setLoading] = useState(true)

    useEffect(() => {
        const fetchDashboardData = async () => {
            try {
                const [reportsResponse] = await Promise.all([
                    axios.get('/api/reports/my-reports')
                ])

                setStats({
                    totalReports: reportsResponse.data.length,
                    recentReports: reportsResponse.data.slice(0, 5),
                    notifications: []
                })
            } catch (error) {
                console.error('Error fetching dashboard data:', error)
            } finally {
                setLoading(false)
            }
        }

        fetchDashboardData()
    }, [])

    if (loading) {
        return (
            <div className="flex justify-center items-center h-64">
                <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-primary-600"></div>
            </div>
        )
    }

    return (
        <div className="space-y-6">
            <div className="flex justify-between items-center">
                <h1 className="text-3xl font-bold text-gray-900">
                    Welcome back, {user.full_name}
                </h1>
                <div className="text-sm text-gray-500">
                    Role: {user.role}
                </div>
            </div>

            {/* Stats Cards */}
            <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
                <div className="bg-white rounded-lg shadow p-6">
                    <div className="flex items-center">
                        <FileText className="h-8 w-8 text-primary-600" />
                        <div className="ml-4">
                            <p className="text-sm font-medium text-gray-600">Total Reports</p>
                            <p className="text-2xl font-bold text-gray-900">{stats.totalReports}</p>
                        </div>
                    </div>
                </div>

                <div className="bg-white rounded-lg shadow p-6">
                    <div className="flex items-center">
                        <Activity className="h-8 w-8 text-green-600" />
                        <div className="ml-4">
                            <p className="text-sm font-medium text-gray-600">Recent Activity</p>
                            <p className="text-2xl font-bold text-gray-900">{stats.recentReports.length}</p>
                        </div>
                    </div>
                </div>

                <div className="bg-white rounded-lg shadow p-6">
                    <div className="flex items-center">
                        <TrendingUp className="h-8 w-8 text-blue-600" />
                        <div className="ml-4">
                            <p className="text-sm font-medium text-gray-600">Analytics</p>
                            <p className="text-2xl font-bold text-gray-900">Available</p>
                        </div>
                    </div>
                </div>
            </div>

            {/* Recent Reports */}
            <div className="bg-white rounded-lg shadow">
                <div className="px-6 py-4 border-b border-gray-200">
                    <h2 className="text-lg font-medium text-gray-900">Recent Reports</h2>
                </div>
                <div className="p-6">
                    {stats.recentReports.length > 0 ? (
                        <div className="space-y-4">
                            {stats.recentReports.map((report) => (
                                <div key={report.id} className="flex items-center justify-between p-4 border border-gray-200 rounded-lg">
                                    <div>
                                        <h3 className="font-medium text-gray-900">{report.test_type}</h3>
                                        <p className="text-sm text-gray-600">
                                            Test Date: {new Date(report.test_date).toLocaleDateString()}
                                        </p>
                                    </div>
                                    <div className="text-sm text-gray-500">
                                        {new Date(report.created_at).toLocaleDateString()}
                                    </div>
                                </div>
                            ))}
                        </div>
                    ) : (
                        <div className="text-center py-8">
                            <FileText className="mx-auto h-12 w-12 text-gray-400" />
                            <h3 className="mt-2 text-sm font-medium text-gray-900">No reports yet</h3>
                            <p className="mt-1 text-sm text-gray-500">
                                {user.role === 'PATIENT'
                                    ? 'Your lab reports will appear here once uploaded by your lab.'
                                    : 'Start by uploading lab reports for your patients.'
                                }
                            </p>
                        </div>
                    )}
                </div>
            </div>

            {/* Security Notice */}
            <div className="bg-blue-50 border border-blue-200 rounded-lg p-4">
                <div className="flex">
                    <AlertTriangle className="h-5 w-5 text-blue-600" />
                    <div className="ml-3">
                        <h3 className="text-sm font-medium text-blue-800">Security Notice</h3>
                        <p className="mt-1 text-sm text-blue-700">
                            All reports are encrypted and access is logged for security. Download tokens expire in 5 minutes.
                        </p>
                    </div>
                </div>
            </div>
        </div>
    )
}

export default Dashboard