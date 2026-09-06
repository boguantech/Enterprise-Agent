export type ApiRecord = Record<string, unknown>;

export interface PaginatedResponse<T> {
  items?: T[];
  data?: T[];
  total: number;
  page: number;
  page_size: number;
}

export interface NormalizedPage<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
}

export function normalizePage<T>(page: PaginatedResponse<T>): NormalizedPage<T> {
  return {
    items: page.data ?? page.items ?? [],
    total: page.total,
    page: page.page,
    page_size: page.page_size,
  };
}
