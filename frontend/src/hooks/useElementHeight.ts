import { useCallback, useLayoutEffect, useRef, useState } from 'react'

export function useElementHeight<T extends HTMLElement>() {
  const [node, setNode] = useState<T | null>(null)
  const [height, setHeight] = useState(0)
  const observerRef = useRef<ResizeObserver | null>(null)

  const ref = useCallback((el: T | null) => {
    setNode(el)
  }, [])

  useLayoutEffect(() => {
    if (!node) {
      setHeight(0)
      return
    }

    const updateHeight = () => {
      setHeight(node.clientHeight)
    }

    updateHeight()

    observerRef.current = new ResizeObserver(updateHeight)
    observerRef.current.observe(node)
    window.addEventListener('resize', updateHeight)

    return () => {
      observerRef.current?.disconnect()
      window.removeEventListener('resize', updateHeight)
    }
  }, [node])

  return { ref, height }
}
