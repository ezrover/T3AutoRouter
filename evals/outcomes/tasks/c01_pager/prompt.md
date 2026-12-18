Pagination in pager.py is broken. Page 1 should be the first page of results, and page_count should round up (23 items at 10 per page is 3 pages; 0 items is 0 pages). Fix it please.
