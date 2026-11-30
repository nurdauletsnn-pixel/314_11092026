Run on Colab (T4): open mpi_cuda_stencil_lab.ipynb -> Runtime -> Run all. It writes distributed_cuda_solver.py,
submission_manifest.json and answers_Q1_Q6.md. Then download and commit all of them.
NOTE: this solver was NOT run end-to-end (no MPI/GPU in the build sandbox; the Numba simulator cannot run 4 concurrent
rank threads). selftest_mock_mpi.py only works if the simulator allows it - ignore it if it errors.
