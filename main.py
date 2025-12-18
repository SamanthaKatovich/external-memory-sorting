#!/usr/bin/python3
import array
import time
import sys
import heapq
import os
import numpy as np
chunk_length = 2 ** 27
block_length = 2 ** 9
num_of_chunk = 8
num_of_block = int(chunk_length / block_length) * num_of_chunk
pre_sort = True 
start_time = time.time()




input_file = sys.argv[1]
output_file = sys.argv[2]

if pre_sort:
    # TODO pre sort 
    # Read and presort.
    # If the file is small (<= one chunk), split it across all 8 runs so none are empty.
    # Otherwise, stream exactly one chunk per run (=1 GiB each) for the 8 GiB input.

    total_bytes = os.path.getsize(input_file)
    total_items = total_bytes // 8  # number of uint64s

    with open(input_file, "rb") as fin:
        if total_items <= chunk_length:
            # --- Small-file path (e.g., 8 MB sample = 1,048,576 items) ---
            arr = np.fromfile(fin, dtype=np.uint64, count=total_items)

            # Split as evenly as possible into 8 slices; ensures each run has data
            base = total_items // num_of_chunk
            extra = total_items % num_of_chunk
            start = 0
            for i in range(num_of_chunk):
                cnt = base + (1 if i < extra else 0)
                slice_arr = arr[start:start+cnt].copy() if cnt > 0 else np.empty(0, dtype=np.uint64)
                if slice_arr.size:
                    slice_arr.sort(kind="quicksort")  # in-place, low overhead
                with open(f"pre_sort_{i}", "wb") as fout:
                    slice_arr.tofile(fout)
                start += cnt
        else:
            # --- Full-size path (8 GiB): one 1 GiB chunk per run ---
            for i in range(num_of_chunk):
                run = np.fromfile(fin, dtype=np.uint64, count=chunk_length)
                if run.size == 0:
                    open(f"pre_sort_{i}", "wb").close()  # keep file present
                    continue
                run.sort(kind="quicksort")  # in-place
                with open(f"pre_sort_{i}", "wb") as fout:
                    run.tofile(fout)


remaining_elements_per_block_in_memory = [
    block_length for _ in range(num_of_chunk)]
remaining_blocks_per_chunk = [
    int(chunk_length / block_length) - 1 for _ in range(num_of_chunk)]
flushed_block = 0
input_buffer = [array.array('Q') for _ in range(num_of_chunk)]
output_buffer = array.array('Q')
# initial load
pre_sort_files = []
for i in range(num_of_chunk):
    pre_sort_files.append(open("pre_sort_%s" % i, "rb"))
for i in range(num_of_chunk):
    input_buffer[i].fromfile(pre_sort_files[i], block_length)
min_heap = []
for i in range(num_of_chunk):
    min_heap.append((input_buffer[i][0], i))
heapq.heapify(min_heap)

with open(output_file, "wb") as file_output:
    # TODO sort and write to output file 
    # Use a k-way merge with a min-heap, reading one block at a time from each run
    # and flushing the output buffer in blocks.
    cursor_in_block = [1 if len(input_buffer[i]) > 0 else 0 for i in range(num_of_chunk)]

    while min_heap:
        val, rid = heapq.heappop(min_heap)
        output_buffer.append(val)

        if len(output_buffer) == block_length:
            output_buffer.tofile(file_output)
            output_buffer = array.array('Q')
            flushed_block += 1

        # Push next value from the same run (rid)
        if cursor_in_block[rid] < len(input_buffer[rid]):
            next_val = input_buffer[rid][cursor_in_block[rid]]
            cursor_in_block[rid] += 1
            heapq.heappush(min_heap, (next_val, rid))
        else:
            # Need to refill from the next block of this run if available
            if remaining_blocks_per_chunk[rid] > 0:
                input_buffer[rid] = array.array('Q')
                try:
                    input_buffer[rid].fromfile(pre_sort_files[rid], block_length)
                except EOFError:
                    pass
                remaining_blocks_per_chunk[rid] -= 1

                if len(input_buffer[rid]) > 0:
                    cursor_in_block[rid] = 1
                    heapq.heappush(min_heap, (input_buffer[rid][0], rid))
            # else: this run is exhausted

    # Final flush for any leftover output
    if len(output_buffer) > 0:
        output_buffer.tofile(file_output)

for i in range(num_of_chunk):
    pre_sort_files[i].close()
print("Time in seconds:")
print(time.time() - start_time)

for i in range(num_of_chunk):
    os.remove("pre_sort_%s" % i)
