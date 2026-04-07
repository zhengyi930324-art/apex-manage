export function repeatArrayParamsSerializer(params: Record<string, unknown>) {
  const searchParams = new URLSearchParams()

  Object.entries(params).forEach(([key, value]) => {
    if (value == null) {
      return
    }

    if (Array.isArray(value)) {
      value.forEach((item) => {
        if (item == null || item === '') {
          return
        }
        searchParams.append(key, String(item))
      })
      return
    }

    if (value !== '') {
      searchParams.append(key, String(value))
    }
  })

  return searchParams.toString()
}
