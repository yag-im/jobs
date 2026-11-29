import logging
import queue
import sys
import threading
import time
from typing import Callable

import schedule

from jobs.jobs.scale_cluster import scale_cluster_job
from jobs.jobs.sync_cluster import sync_cluster_job
from jobs.jobs.trim_sessions import trim_sessions_job
from jobs.log import init_log
from jobs.settings import settings


def worker_main(jobqueue: queue.Queue) -> None:
    while 1:
        job_func = jobqueue.get()
        job_func()
        jobqueue.task_done()


def enqueue_if_empty(jobqueue: queue.Queue, job_func: Callable) -> None:
    if jobqueue.empty():
        jobqueue.put(job_func)


if __name__ == "__main__":
    # TODO: use a setting for log_level
    init_log(settings.log_format)
    logging.info("starting asynchronous jobs...")

    trim_sessions_queue: queue.Queue = queue.Queue()
    scale_cluster_queue: queue.Queue = queue.Queue()
    sync_cluster_queue: queue.Queue = queue.Queue()

    if settings.enable_cluster_sync_job:
        logging.info("CLUSTER_SYNC_JOB is enabled")
        schedule.every(66).seconds.do(enqueue_if_empty, sync_cluster_queue, sync_cluster_job)
    if settings.enable_cluster_scale_job:
        logging.info("CLUSTER_SCALE_JOB is enabled")
        schedule.every(1).minutes.do(enqueue_if_empty, scale_cluster_queue, scale_cluster_job)
    if settings.enable_sessions_trim_job:
        logging.info("SESSIONS_TRIM_JOB is enabled")
        schedule.every(5).seconds.do(enqueue_if_empty, trim_sessions_queue, trim_sessions_job)

    if not any(
        [settings.enable_cluster_sync_job, settings.enable_cluster_scale_job, settings.enable_sessions_trim_job]
    ):
        logging.info("no jobs enabled, exiting")
        sys.exit(0)

    worker_thread = threading.Thread(target=worker_main, args=(trim_sessions_queue,))
    worker_thread.start()

    scale_worker_thread = threading.Thread(target=worker_main, args=(scale_cluster_queue,))
    scale_worker_thread.start()

    sync_worker_thread = threading.Thread(target=worker_main, args=(sync_cluster_queue,))
    sync_worker_thread.start()

    while 1:
        schedule.run_pending()
        time.sleep(1)
