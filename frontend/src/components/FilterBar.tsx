import React, { useState } from 'react'
import { Filter, Plus, RotateCcw, X } from 'lucide-react'
import { Badge, Button, Card, CardContent, Input, Select } from '@/components/ui/primitives'
import type { FilterCondition, FilterGroup } from '@/types'

interface FilterBarProps {
  columns: string[]
  activeFilters: FilterGroup | null
  onApply: (filters: FilterGroup | null) => Promise<void> | void
}

export const FilterBar: React.FC<FilterBarProps> = ({ columns, activeFilters, onApply }) => {
  const [open, setOpen] = useState(false)
  const [logic, setLogic] = useState<'AND' | 'OR'>(activeFilters?.logic || 'AND')
  const [conditions, setConditions] = useState<FilterCondition[]>(activeFilters?.conditions || [])
  const [col, setCol] = useState(columns[0] || '')
  const [op, setOp] = useState<FilterCondition['operator']>('eq')
  const [val, setVal] = useState('')
  const [valEnd, setValEnd] = useState('')

  const activeCount = activeFilters?.conditions?.length || 0

  const addCondition = () => {
    const targetCol = col || columns[0]
    if (!targetCol) return
    const next: FilterCondition = { column: targetCol, operator: op, value: val, value_end: valEnd || undefined }
    const updated = [...conditions, next]
    setConditions(updated)
    setVal('')
    setValEnd('')
  }

  const removeCondition = (idx: number) => {
    setConditions(conditions.filter((_, i) => i !== idx))
  }

  const handleApply = async () => {
    if (conditions.length === 0) {
      await onApply(null)
    } else {
      await onApply({ logic, conditions })
    }
    setOpen(false)
  }

  const handleReset = async () => {
    setConditions([])
    await onApply(null)
    setOpen(false)
  }

  return (
    <div className="space-y-2">
      <div className="flex flex-wrap items-center gap-2">
        <Button variant={activeCount > 0 ? 'default' : 'outline'} size="sm" onClick={() => setOpen(!open)}>
          <Filter className="h-3.5 w-3.5" />
          Global Filters {activeCount > 0 ? `(${activeCount})` : ''}
        </Button>
        {activeFilters?.conditions?.map((c, idx) => (
          <Badge key={idx} variant="default" className="gap-1.5">
            <span>
              {c.column} {c.operator} {c.value ?? ''}
              {c.operator === 'between' ? ` – ${c.value_end}` : ''}
            </span>
          </Badge>
        ))}
        {activeCount > 0 && (
          <Button variant="ghost" size="sm" onClick={handleReset}>
            <RotateCcw className="h-3.5 w-3.5" />
            Reset
          </Button>
        )}
      </div>

      {open && (
        <Card className="border-primary/30 bg-card/95">
          <CardContent className="space-y-3 pt-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <span className="text-xs font-medium text-muted-foreground">Combine conditions with:</span>
                <Select value={logic} onChange={(e) => setLogic(e.target.value as 'AND' | 'OR')} className="w-24 h-8 text-xs">
                  <option value="AND">AND</option>
                  <option value="OR">OR</option>
                </Select>
              </div>
              <Button variant="ghost" size="sm" onClick={() => setOpen(false)}>
                <X className="h-4 w-4" />
              </Button>
            </div>

            <div className="grid grid-cols-1 gap-2 sm:grid-cols-12">
              <Select value={col || columns[0] || ''} onChange={(e) => setCol(e.target.value)} className="sm:col-span-3">
                {columns.map((c) => (
                  <option key={c} value={c}>
                    {c}
                  </option>
                ))}
              </Select>
              <Select
                value={op}
                onChange={(e) => setOp(e.target.value as FilterCondition['operator'])}
                className="sm:col-span-3"
              >
                <option value="eq">Equals (=)</option>
                <option value="neq">Not Equals (!=)</option>
                <option value="contains">Contains</option>
                <option value="not_contains">Not Contains</option>
                <option value="gt">Greater Than (&gt;)</option>
                <option value="gte">Greater or Equal (&gt;=)</option>
                <option value="lt">Less Than (&lt;)</option>
                <option value="lte">Less or Equal (&lt;=)</option>
                <option value="between">Between</option>
                <option value="in">In List (comma-sep)</option>
                <option value="is_null">Is Null</option>
                <option value="not_null">Is Not Null</option>
              </Select>
              {!['is_null', 'not_null'].includes(op) && (
                <Input
                  placeholder="Value..."
                  value={val}
                  onChange={(e) => setVal(e.target.value)}
                  className={op === 'between' ? 'sm:col-span-2' : 'sm:col-span-4'}
                />
              )}
              {op === 'between' && (
                <Input
                  placeholder="End value..."
                  value={valEnd}
                  onChange={(e) => setValEnd(e.target.value)}
                  className="sm:col-span-2"
                />
              )}
              <Button variant="secondary" onClick={addCondition} className="sm:col-span-2">
                <Plus className="h-4 w-4" />
                Add
              </Button>
            </div>

            {conditions.length > 0 && (
              <div className="space-y-1.5">
                {conditions.map((c, idx) => (
                  <div key={idx} className="flex items-center justify-between rounded-md bg-secondary/60 px-3 py-1.5 text-xs">
                    <span>
                      <strong>{c.column}</strong> {c.operator} <code>{String(c.value ?? '')}</code>
                      {c.operator === 'between' ? ` and ${c.value_end}` : ''}
                    </span>
                    <button onClick={() => removeCondition(idx)} className="text-muted-foreground hover:text-destructive">
                      <X className="h-3.5 w-3.5" />
                    </button>
                  </div>
                ))}
              </div>
            )}

            <div className="flex justify-end gap-2">
              <Button variant="outline" size="sm" onClick={handleReset}>
                Clear All
              </Button>
              <Button size="sm" onClick={handleApply}>
                Apply Filters
              </Button>
            </div>
          </CardContent>
        </Card>
      )}
    </div>
  )
}
