import { Router } from 'express';
import { query } from '../db.js';
import { requireAuth, requireRole } from '../middleware/auth.js';
import { validate } from '../middleware/validate.js';
import { analyticsSalesQuerySchema } from '../schemas.js';

export async function loadSalesAnalytics({ from, to, branch }, queryFn = query) {
  const params = [from, to];
  let branchClause = '';
  if (branch) {
    params.push(branch);
    branchClause = ` AND t.branch = $${params.length}`;
  }
  const where = `t.cancelled_at IS NULL
    AND t.occurred_at >= ($1::date::timestamp AT TIME ZONE 'Asia/Jakarta')
    AND t.occurred_at < (($2::date + 1)::timestamp AT TIME ZONE 'Asia/Jakarta')${branchClause}`;

  const [summaryResult, trendResult] = await Promise.all([
    queryFn(
      `WITH filtered_transactions AS (
         SELECT t.id, t.total
         FROM transactions t
         WHERE ${where}
       ),
       summary AS (
         SELECT count(*) AS transactions,
                COALESCE(sum(total), 0)::numeric AS revenue,
                COALESCE(round(avg(total)), 0)::numeric AS average_ticket
         FROM filtered_transactions
       ),
       costs AS (
         SELECT count(*) FILTER (WHERE i.id IS NULL OR i.unit_cost IS NULL) AS missing_cost_items,
                COALESCE(sum(i.unit_cost::numeric * i.stock_qty), 0)::numeric AS cost_of_goods
         FROM filtered_transactions t
         LEFT JOIN transaction_items i ON i.transaction_id = t.id
       )
       SELECT summary.transactions, summary.revenue, summary.average_ticket,
              costs.missing_cost_items,
              CASE WHEN costs.missing_cost_items = 0
                THEN summary.revenue - costs.cost_of_goods
                ELSE NULL
              END AS gross_profit
       FROM summary CROSS JOIN costs`,
      params
    ),
    queryFn(
      `SELECT to_char((t.occurred_at AT TIME ZONE 'Asia/Jakarta')::date, 'YYYY-MM-DD') AS date,
              count(*) AS transactions,
              COALESCE(sum(t.total), 0)::numeric AS revenue
       FROM transactions t
       WHERE ${where}
       GROUP BY (t.occurred_at AT TIME ZONE 'Asia/Jakarta')::date
       ORDER BY (t.occurred_at AT TIME ZONE 'Asia/Jakarta')::date`,
      params
    ),
  ]);
  const summary = summaryResult.rows[0];

  return {
    from,
    to,
    branch: branch || null,
    summary: {
      transactions: Number(summary.transactions),
      revenue: Number(summary.revenue),
      average_ticket: Number(summary.average_ticket),
      gross_profit: summary.gross_profit == null ? null : Number(summary.gross_profit),
      cost_missing_items: Number(summary.missing_cost_items),
    },
    trend: trendResult.rows.map((row) => ({
      date: row.date,
      transactions: Number(row.transactions),
      revenue: Number(row.revenue),
    })),
  };
}

export function createAnalyticsRouter({ queryFn = query } = {}) {
  const router = Router();
  router.use(requireAuth, requireRole('owner'));

  router.get('/sales', validate(analyticsSalesQuerySchema, 'query'), async (req, res, next) => {
    try {
      const data = await loadSalesAnalytics(req.valid.query, queryFn);
      res.json({ success: true, data });
    } catch (err) {
      next(err);
    }
  });

  return router;
}

export default createAnalyticsRouter();
