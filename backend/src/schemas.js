import Joi from 'joi';

const price = Joi.number().integer().min(0).max(100_000_000).messages({
  'number.base': 'Harga harus berupa angka',
  'number.integer': 'Harga harus bilangan bulat (rupiah)',
  'number.min': 'Harga tidak boleh negatif',
});

const stock = Joi.number().integer().min(0).max(1_000_000).messages({
  'number.base': 'Stok harus berupa angka',
  'number.integer': 'Stok harus bilangan bulat',
  'number.min': 'Stok tidak boleh negatif',
});

export const loginSchema = Joi.object({
  username: Joi.string().trim().min(1).max(100).required(),
  password: Joi.string().min(1).required(),
});

export const productCreateSchema = Joi.object({
  sku: Joi.string().trim().max(50).required(),
  name: Joi.string().trim().min(1).max(150).required(),
  category: Joi.string().trim().max(60).default('Lainnya'),
  unit: Joi.string().trim().max(20).default('pcs'),
  pack_unit: Joi.string().trim().min(1).max(20).allow(null).default(null),
  pack_size: Joi.number().integer().min(2).max(100_000).allow(null).default(null),
  pack_price: price.allow(null).default(null),
  price: price.required(),
  cost_price: price.allow(null).default(null),
  cost_pack_price: price.allow(null).default(null),
  stock: stock.default(2),
  stock_alfiamart1: stock.default(1),
  stock_alfiamart2: stock.default(1),
  image_url: Joi.string().allow('', null).max(300_000),
  description: Joi.string().trim().allow('', null).max(2000),
});

export const productUpdateSchema = Joi.object({
  sku: Joi.string().trim().min(1).max(50),
  name: Joi.string().trim().min(1).max(150),
  category: Joi.string().trim().max(60),
  unit: Joi.string().trim().max(20),
  pack_unit: Joi.string().trim().min(1).max(20).allow(null),
  pack_size: Joi.number().integer().min(2).max(100_000).allow(null),
  pack_price: price.allow(null),
  price,
  cost_price: price.allow(null),
  cost_pack_price: price.allow(null),
  stock,
  stock_alfiamart1: stock,
  stock_alfiamart2: stock,
  is_active: Joi.boolean(),
  image_url: Joi.string().allow('', null).max(300_000),
  description: Joi.string().trim().allow('', null).max(2000),
}).min(1);

export const productListQuery = Joi.object({
  q: Joi.string().trim().allow(''),
  category: Joi.string().trim(),
  page: Joi.number().integer().min(1).default(1),
  limit: Joi.number().integer().min(1).max(200).default(50),
});

export const idParam = Joi.object({ id: Joi.string().guid().required() });
export const historyIdParam = Joi.object({ id: Joi.number().integer().min(1).required() });

export const importSchema = Joi.object({
  rows: Joi.array().items(Joi.object().unknown(true)).min(1).max(1000).required(),
});
export const importRowSchema = Joi.object({
  sku: Joi.string().trim().max(50).required(),
  name: Joi.string().trim().min(1).max(150).required(),
  category: Joi.string().trim().max(60),
  unit: Joi.string().trim().max(20),
  pack_unit: Joi.string().trim().min(1).max(20).allow(null),
  pack_size: Joi.number().integer().min(2).max(100_000).allow(null),
  pack_price: price.allow(null),
  price,
  stock_alfiamart1: stock,
  stock_alfiamart2: stock,
  is_active: Joi.boolean(),
  image_url: Joi.string().allow('', null).max(300_000),
  description: Joi.string().trim().allow('', null).max(2000),
}).required();

const occurredAt = Joi.date().iso().custom((value, helpers) =>
  (value.getTime() > Date.now() + 5 * 60 * 1000 ? helpers.message('Waktu transaksi tidak boleh di masa depan') : value));

const transactionItemSchema = Joi.object({
  product_id: Joi.string().guid().required(),
  qty: Joi.number().integer().min(1).max(1000).required(),
  sell_unit: Joi.string().valid('unit', 'pack').default('unit'),
});

export const transactionSchema = Joi.object({
  client_id: Joi.string().guid().required(),
  payment_method: Joi.string().valid('tunai', 'qris', 'transfer').required(),
  cash_received: Joi.number().min(0).allow(null),
  change_amount: Joi.number().min(0).allow(null),
  bank_name: Joi.string().trim().max(150).allow('', null),
  branch: Joi.string().valid('alfiamart1', 'alfiamart2'),
  // Toleransi 5 menit untuk jam perangkat kasir yang sedikit lebih maju dari server
  occurred_at: occurredAt.required(),
  items: Joi.array().items(transactionItemSchema.keys({
    // harga yang dilihat kasir saat transaksi (penting untuk transaksi offline).
    // Jika tidak dikirim, server memakai harga produk saat ini.
    unit_price: price,
  })).min(1).max(100).required(),
});
export const transactionUpdateSchema = Joi.object({
  payment_method: Joi.string().valid('tunai', 'qris', 'transfer').required(),
  occurred_at: occurredAt.required(),
  items: Joi.array().items(transactionItemSchema.keys({ unit_price: price.required() })).min(1).max(100).required(),
});
export const transactionBatchSchema = Joi.object({
  transactions: Joi.array().min(1).max(50).required(),
});

export const dateRangeQuery = Joi.object({
  from: Joi.date().iso(),
  to: Joi.date().iso(),
  page: Joi.number().integer().min(1).default(1),
  limit: Joi.number().integer().min(1).max(500).default(100),
  branch: Joi.string().valid('alfiamart1', 'alfiamart2'),
  payment_method: Joi.string().valid('tunai', 'qris', 'transfer'),
});

export const chatSchema = Joi.object({
  message: Joi.string().trim().min(1).max(500).required(),
  session_id: Joi.string().guid().required(),
  channel: Joi.string().valid('web', 'telegram').default('web'),
});

export const chatSessionParamSchema = Joi.object({
  session_id: Joi.string().guid().required(),
});

export const summaryQuerySchema = Joi.object({
  type: Joi.string().valid('sales', 'price_changes').required(),
  period: Joi.string()
    .valid(
      'hari_ini',
      'kemarin',
      '7_hari_terakhir',
      'minggu_ini',
      'minggu_lalu',
      'bulan_ini',
      'bulan_lalu'
    )
    .default('kemarin'),
});

const analyticsDate = Joi.string()
  .pattern(/^\d{4}-\d{2}-\d{2}$/)
  .custom((value, helpers) => {
    const parsed = new Date(`${value}T00:00:00.000Z`);
    return Number.isNaN(parsed.getTime()) || parsed.toISOString().slice(0, 10) !== value
      ? helpers.message('Tanggal harus valid dengan format YYYY-MM-DD')
      : value;
  });

export const analyticsSalesQuerySchema = Joi.object({
  from: analyticsDate.required(),
  to: analyticsDate.required(),
  branch: Joi.string().valid('alfiamart1', 'alfiamart2'),
}).custom((value, helpers) => {
  const days = (Date.parse(`${value.to}T00:00:00.000Z`) - Date.parse(`${value.from}T00:00:00.000Z`)) / 86_400_000;
  if (days < 0) return helpers.message('Tanggal awal tidak boleh melewati tanggal akhir');
  if (days > 365) return helpers.message('Rentang analitik maksimal satu tahun');
  return value;
});
