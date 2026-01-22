import React, { useState, useEffect } from 'react'
import { useAuth } from '../contexts/AuthContext'
import { Line } from 'react-chartjs-2'
import {
    Chart as ChartJS,
    CategoryScale,
    LinearScale,
    PointElement,
    LineElement,
    Title,
    Tooltip,
    Legend,
} from 'chart.js'
import { TrendingUp, AlertTriangle, Activity, Users } from 'lucide-react'
import axios from 'axios'

ChartJS.register(
    CategoryScale,
    LinearScale,
    PointElement,
    LineElement,
    Title,
    Tooltip,
    Legend
)

const Analytics = () => {
    const { user } = useAuth()
    const [labValues, setLabValues] = useState([])
    const [summary, setSummary] = useState(null)
    const [similarPatterns, setSimilarPatterns] = useState(null)
    const [loading, setLoading] = useState(true)

    useEffect(() => {
        if (user.role === 'PATIENT') {
            fetchAnalytics()
        }
    }, [user.role])

    const fetchAnalytics = async () => {
        try {
            const [valuesResponse, summaryResponse, patternsResponse] = await Promise.all([
                axios.get('/api/analytics/lab-values'),
                axios.get('/api/analytics/summary'),
                axios.get('/api/analytics/similar-patterns')
            ])

            setLabValues(valuesResponse.data)
            setSummary(summaryResponse.data)
            setSimilarPatterns(patternsResponse.data)
        } catch (error) {
            console.error('Error fetching analytics:', error)
        } finally {
            setLoading(false)
        }
    }

    const getChartData = (testName) => {
        const testValues = labValues.filter(lv => lv.test_name === testName)
        const sortedValues = testValues.sort((a, b) => new Date(a.test_date) - new Date(b.test_date))

        return {
            labels: sortedValues.map(lv => new Date(lv.test_date).toLocaleDateString()),
            datasets: [
                {
                    label: `${testName} (${sortedValues[0]?.unit || ''})`,
                    data: sortedValues.map(lv => lv.value),
                    borderColor: 'rgb(59, 130, 246)',
                    backgroundColor: 'rgba(59, 130, 246, 0.1)',
                    tension: 0.1,
                },
            ],
        }
    }

    const chartOptions = {
        responsive: true,
        plugins: {
            legend: {
                position: 'top',
            },
            title: {
                display: true,
                text: 'Lab Value Trends',
            },
        },
        scales: {
            y: {
                beginAtZero: false,
            },
        },
    }

    if (user.role !== 'PATIENT') {
        return (
            <div className="text-center py-8">
                <Activity className="mx-auto h-12 w-12 text-gray-400" />
                <h3 className="mt-2 text-sm font-medium text-gray-900">Analytics Not Available</h3>
                <p className="mt-1 text-sm text-gray-500">
                    Analytics are only available for patient accounts.
                </p>
            </div>
        )
    }

    if (loading) {
        return (
            <div className="flex justify-center items-center h-64">
                <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-primary-600"></div>
            </div>
        )
    }

    const uniqueTests = [...new Set(labValues.map(lv => lv.test_name))]

    return (
        <div className="space-y-6">
            <div className="flex justify-between items-center">
                <h1 className="text-3xl font-bold text-gray-900">Health Analytics</h1>
            </div>

            {/* Summary Cards */}
            {summary && (
                <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
                    <div className="bg-white rounded-lg shadow p-6">
                        <div className="flex items-center">
                            <Activity className="h-8 w-8 text-blue-600" />
                            <div className="ml-4">
                                <p className="text-sm font-medium text-gray-600">Recent Tests</p>
                                <p className="text-2xl font-bold text-gray-900">{summary.recent_tests.length}</p>
                            </div>
                        </div>
                    </div>

                    <div className="bg-white rounded-lg shadow p-6">
                        <div className="flex items-center">
                            <AlertTriangle className="h-8 w-8 text-yellow-600" />
                            <div className="ml-4">
                                <p className="text-sm font-medium text-gray-600">Risk Flags</p>
                                <p className="text-2xl font-bold text-gray-900">{summary.risk_flags.length}</p>
                            </div>
                        </div>
                    </div>

                    <div className="bg-white rounded-lg shadow p-6">
                        <div className="flex items-center">
                            <TrendingUp className="h-8 w-8 text-green-600" />
                            <div className="ml-4">
                                <p className="text-sm font-medium text-gray-600">Trend Status</p>
                                <p className="text-2xl font-bold text-gray-900 capitalize">
                                    {summary.trend_analysis.trend}
                                </p>
                            </div>
                        </div>
                    </div>
                </div>
            )}

            {/* Risk Flags */}
            {summary && summary.risk_flags.length > 0 && (
                <div className="bg-yellow-50 border border-yellow-200 rounded-lg p-4">
                    <div className="flex">
                        <AlertTriangle className="h-5 w-5 text-yellow-600" />
                        <div className="ml-3">
                            <h3 className="text-sm font-medium text-yellow-800">Risk Flags Detected</h3>
                            <div className="mt-2 space-y-1">
                                {summary.risk_flags.map((flag, index) => (
                                    <p key={index} className="text-sm text-yellow-700">{flag}</p>
                                ))}
                            </div>
                        </div>
                    </div>
                </div>
            )}

            {/* Recommendations */}
            {summary && summary.trend_analysis.recommended_followup.length > 0 && (
                <div className="bg-blue-50 border border-blue-200 rounded-lg p-4">
                    <div className="flex">
                        <Activity className="h-5 w-5 text-blue-600" />
                        <div className="ml-3">
                            <h3 className="text-sm font-medium text-blue-800">Recommended Follow-up</h3>
                            <div className="mt-2 space-y-1">
                                {summary.trend_analysis.recommended_followup.map((rec, index) => (
                                    <p key={index} className="text-sm text-blue-700">• {rec}</p>
                                ))}
                            </div>
                        </div>
                    </div>
                </div>
            )}

            {/* Charts */}
            {uniqueTests.length > 0 && (
                <div className="space-y-6">
                    {uniqueTests.map(testName => (
                        <div key={testName} className="bg-white rounded-lg shadow p-6">
                            <h3 className="text-lg font-medium text-gray-900 mb-4">{testName} Trends</h3>
                            <div className="h-64">
                                <Line data={getChartData(testName)} options={chartOptions} />
                            </div>
                        </div>
                    ))}
                </div>
            )}

            {/* Similar Patterns */}
            {similarPatterns && similarPatterns.recommendations.length > 0 && (
                <div className="bg-white rounded-lg shadow p-6">
                    <div className="flex items-center mb-4">
                        <Users className="h-5 w-5 text-primary-600" />
                        <h3 className="ml-2 text-lg font-medium text-gray-900">Similar Patient Patterns</h3>
                    </div>
                    <p className="text-sm text-gray-600 mb-4">{similarPatterns.message}</p>
                    <div className="space-y-3">
                        {similarPatterns.recommendations.map((rec, index) => (
                            <div key={index} className="border border-gray-200 rounded-lg p-4">
                                <div className="flex justify-between items-start">
                                    <div>
                                        <p className="font-medium text-gray-900">
                                            Similar Pattern #{rec.similarity_rank}
                                        </p>
                                        <p className="text-sm text-gray-600">
                                            Similarity Score: {rec.similarity_score}
                                        </p>
                                    </div>
                                    <div className="text-right">
                                        <p className="text-sm font-medium text-gray-900">Common Follow-ups:</p>
                                        <div className="text-sm text-gray-600">
                                            {rec.common_followup_tests.join(', ') || 'None'}
                                        </div>
                                    </div>
                                </div>
                            </div>
                        ))}
                    </div>
                    <p className="text-xs text-gray-500 mt-4">{similarPatterns.note}</p>
                </div>
            )}

            {/* No Data State */}
            {labValues.length === 0 && (
                <div className="text-center py-8">
                    <Activity className="mx-auto h-12 w-12 text-gray-400" />
                    <h3 className="mt-2 text-sm font-medium text-gray-900">No Lab Data Available</h3>
                    <p className="mt-1 text-sm text-gray-500">
                        Analytics will appear here once your lab values are recorded.
                    </p>
                </div>
            )}
        </div>
    )
}

export default Analytics