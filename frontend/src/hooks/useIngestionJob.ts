import { useQuery } from '@tanstack/react-query'

import { getIngestionJob } from '../api/rag'
import { refetchIntervalFor } from '../utils/ingestion'

/**
 * 轮询单个 ingestion job。
 * refetchInterval 由状态推导：pending / running 继续轮询，succeeded / failed 返回 false 停止。
 */
export function useIngestionJob(jobId: string) {
  return useQuery({
    queryKey: ['ingestion-job', jobId],
    queryFn: ({ signal }) => getIngestionJob(jobId, signal),
    refetchInterval: (query) => refetchIntervalFor(query.state.data?.status),
    retry: 2,
  })
}
