import { useEffect, useState } from 'react';
import api, { errorMessage } from '../api/client.js';
import { useToast } from './Toast.jsx';
import Modal from './Modal.jsx';
import { QrCode, Landmark, Upload, Plus, Pencil, Trash2, Save, X } from 'lucide-react';

function readFileAsDataUrl(file, maxWidth = 800, mimeType = 'image/png', quality = 0.9) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => {
      const img = new Image();
      img.onload = () => {
        const scale = img.width > maxWidth ? maxWidth / img.width : 1;
        const canvas = document.createElement('canvas');
        canvas.width = Math.round(img.width * scale);
        canvas.height = Math.round(img.height * scale);
        const ctx = canvas.getContext('2d');
        ctx.drawImage(img, 0, 0, canvas.width, canvas.height);
        resolve(canvas.toDataURL(mimeType, quality));
      };
      img.onerror = () => resolve(reader.result);
      img.src = reader.result;
    };
    reader.onerror = reject;
    reader.readAsDataURL(file);
  });
}

const emptyBank = { id: '', bank_name: '', logo_url: '', account_name: '', account_number: '' };

export default function KelolaTransaksiModal({ open, onClose, settings, onSaved }) {
  const toast = useToast();
  const [qrisImage, setQrisImage] = useState('');
  const [banks, setBanks] = useState([]);
  const [bankForm, setBankForm] = useState(emptyBank);
  const [editingBankId, setEditingBankId] = useState(null);
  const [showBankForm, setShowBankForm] = useState(false);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (open) {
      setQrisImage(settings?.qris_image || '');
      setBanks(Array.isArray(settings?.banks) ? settings.banks : []);
      setBankForm(emptyBank);
      setEditingBankId(null);
      setShowBankForm(false);
    }
  }, [open, settings]);

  const handleQrisUpload = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    try {
      const dataUrl = await readFileAsDataUrl(file, 900);
      setQrisImage(dataUrl);
    } catch {
      toast.error('Gagal membaca gambar QRIS');
    }
    e.target.value = '';
  };

  const handleLogoUpload = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    try {
      const dataUrl = await readFileAsDataUrl(file, 96, 'image/webp', 0.7);
      setBankForm((prev) => ({ ...prev, logo_url: dataUrl }));
    } catch {
      toast.error('Gagal membaca logo bank');
    }
    e.target.value = '';
  };

  const handleSaveBankItem = (e) => {
    e.preventDefault();
    if (!bankForm.bank_name.trim() || !bankForm.account_name.trim() || !bankForm.account_number.trim()) {
      toast.error('Nama bank, pemilik rekening, dan nomor rekening wajib diisi');
      return;
    }
    if (editingBankId) {
      setBanks((prev) =>
        prev.map((b) => (b.id === editingBankId ? { ...bankForm, id: editingBankId } : b))
      );
    } else {
      const id = `bank-${Date.now()}`;
      setBanks((prev) => [...prev, { ...bankForm, id }]);
    }
    setBankForm(emptyBank);
    setEditingBankId(null);
    setShowBankForm(false);
  };

  const handleEditBank = (b) => {
    setBankForm({ ...b });
    setEditingBankId(b.id);
    setShowBankForm(true);
  };

  const handleDeleteBank = (id) => {
    setBanks((prev) => prev.filter((b) => b.id !== id));
  };

  const handleSaveAll = async () => {
    setSaving(true);
    try {
      const res = await api.put('/payment-settings', {
        qris_image: qrisImage,
        banks,
      });
      onSaved(res.data?.data || { qris_image: qrisImage, banks });
      toast.success('Pengaturan transaksi berhasil disimpan ke database');
      onClose();
    } catch (err) {
      toast.error(errorMessage(err));
    } finally {
      setSaving(false);
    }
  };

  if (!open) return null;

  return (
    <Modal onClose={onClose} title="Kelola Transaksi (QRIS & Rekening Bank)" wide>
      <div className="space-y-6">
        {/* Bagian QRIS */}
        <div className="rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-4 space-y-3">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <QrCode size={18} className="text-[#D6212A]" />
              <h3 className="font-bold text-sm text-[#0F172A]">Foto QRIS</h3>
            </div>
            <div className="flex items-center gap-2">
              <label className="btn btn-secondary btn-sm cursor-pointer">
                <Upload size={14} />
                Upload QRIS
                <input type="file" accept="image/*" className="hidden" onChange={handleQrisUpload} />
              </label>
              {qrisImage && (
                <button
                  type="button"
                  className="btn btn-secondary btn-sm text-[#DC2626]"
                  onClick={() => setQrisImage('')}
                >
                  <Trash2 size={14} />
                  Hapus
                </button>
              )}
            </div>
          </div>
          {qrisImage ? (
            <div className="flex justify-center rounded-lg border border-[#E2E8F0] bg-white p-3">
              <img src={qrisImage} alt="QRIS Toko" className="max-h-56 object-contain" />
            </div>
          ) : (
            <p className="text-xs text-[#64748B]">Belum ada foto QRIS yang diupload.</p>
          )}
        </div>

        {/* Bagian Bank Transfer */}
        <div className="rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-4 space-y-3">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Landmark size={18} className="text-[#D6212A]" />
              <h3 className="font-bold text-sm text-[#0F172A]">Rekening Bank Transfer</h3>
            </div>
            {!showBankForm && (
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                onClick={() => {
                  setBankForm(emptyBank);
                  setEditingBankId(null);
                  setShowBankForm(true);
                }}
              >
                <Plus size={14} />
                Tambah Bank
              </button>
            )}
          </div>

          {showBankForm && (
            <form onSubmit={handleSaveBankItem} className="rounded-xl border border-[#CBD5E1] bg-white p-4 space-y-3">
              <div className="flex items-center justify-between">
                <span className="text-xs font-bold text-[#0F172A] uppercase">
                  {editingBankId ? 'Edit Rekening Bank' : 'Tambah Rekening Bank'}
                </span>
                <button
                  type="button"
                  onClick={() => setShowBankForm(false)}
                  className="text-[#64748B] hover:text-[#0F172A]"
                >
                  <X size={16} />
                </button>
              </div>
              <div className="grid gap-3 sm:grid-cols-2">
                <div>
                  <label className="label text-xs">Nama Bank</label>
                  <input
                    type="text"
                    className="field text-sm"
                    placeholder="Contoh: BCA / BRI / Mandiri"
                    value={bankForm.bank_name}
                    onChange={(e) => setBankForm((p) => ({ ...p, bank_name: e.target.value }))}
                    required
                  />
                </div>
                <div>
                  <label className="label text-xs">Nomor Rekening</label>
                  <input
                    type="text"
                    className="field text-sm font-mono"
                    placeholder="Contoh: 1234567890"
                    value={bankForm.account_number}
                    onChange={(e) => setBankForm((p) => ({ ...p, account_number: e.target.value }))}
                    required
                  />
                </div>
                <div>
                  <label className="label text-xs">Nama Pemilik Rekening</label>
                  <input
                    type="text"
                    className="field text-sm"
                    placeholder="Contoh: SRC Alfiamart"
                    value={bankForm.account_name}
                    onChange={(e) => setBankForm((p) => ({ ...p, account_name: e.target.value }))}
                    required
                  />
                </div>
                <div>
                  <label className="label text-xs">Logo Bank (Opsional)</label>
                  <div className="flex items-center gap-2">
                    <label className="btn btn-secondary btn-sm cursor-pointer">
                      <Upload size={14} />
                      Pilih Logo
                      <input type="file" accept="image/*" className="hidden" onChange={handleLogoUpload} />
                    </label>
                    {bankForm.logo_url && (
                      <img src={bankForm.logo_url} alt="Logo" className="h-8 w-8 object-contain rounded border border-[#E2E8F0] bg-white p-0.5" />
                    )}
                  </div>
                </div>
              </div>
              <div className="flex justify-end gap-2">
                <button type="button" className="btn btn-secondary btn-sm" onClick={() => setShowBankForm(false)}>
                  Batal
                </button>
                <button type="submit" className="btn btn-primary btn-sm">
                  {editingBankId ? 'Simpan Perubahan' : 'Tambahkan'}
                </button>
              </div>
            </form>
          )}

          {banks.length === 0 ? (
            <p className="text-xs text-[#64748B]">Belum ada rekening bank yang ditambahkan.</p>
          ) : (
            <div className="space-y-2">
              {banks.map((b) => (
                <div
                  key={b.id}
                  className="flex items-center justify-between gap-3 rounded-lg border border-[#E2E8F0] bg-white p-3"
                >
                  <div className="flex items-center gap-3 min-w-0">
                    {b.logo_url ? (
                      <img src={b.logo_url} alt={b.bank_name} className="h-9 w-9 shrink-0 object-contain rounded border border-[#E2E8F0] p-0.5" />
                    ) : (
                      <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded bg-[#F1F5F9] text-[#64748B]">
                        <Landmark size={18} />
                      </div>
                    )}
                    <div className="min-w-0">
                      <p className="font-bold text-sm text-[#0F172A] truncate">{b.bank_name}</p>
                      <p className="text-xs text-[#475569] font-mono truncate">
                        {b.account_number} · a.n. {b.account_name}
                      </p>
                    </div>
                  </div>
                  <div className="flex items-center gap-1.5 shrink-0">
                    <button
                      type="button"
                      className="btn btn-secondary btn-sm !px-2"
                      onClick={() => handleEditBank(b)}
                      title="Edit Bank"
                    >
                      <Pencil size={14} />
                    </button>
                    <button
                      type="button"
                      className="btn btn-secondary btn-sm !px-2 text-[#DC2626]"
                      onClick={() => handleDeleteBank(b.id)}
                      title="Hapus Bank"
                    >
                      <Trash2 size={14} />
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="flex justify-end gap-2 border-t border-[#E2E8F0] pt-4">
          <button type="button" className="btn btn-secondary" onClick={onClose}>
            Batal
          </button>
          <button type="button" className="btn btn-primary" disabled={saving} onClick={handleSaveAll}>
            <Save size={16} />
            {saving ? 'Menyimpan...' : 'Simpan ke Database'}
          </button>
        </div>
      </div>
    </Modal>
  );
}
