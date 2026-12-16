import { useCallback, useEffect, useState } from 'react';
import api, { errorMessage } from '../api/client.js';
import { useToast } from '../components/Toast.jsx';
import { useAuth } from '../auth.jsx';
import { AlertCircle, Eye, EyeOff, KeyRound, Save, ShieldCheck, Store, User } from 'lucide-react';

function roleTitle(u) {
  if (u.role === 'owner') return 'Akun Owner';
  if (u.branch === 'alfiamart2' || u.username === 'alfiamartdua') return 'Kasir Alfiamart 2';
  return 'Kasir Alfiamart 1';
}

export default function Akun() {
  const toast = useToast();
  const { user: currentUser, logout } = useAuth();
  const [users, setUsers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [forms, setForms] = useState({});
  const [showPass, setShowPass] = useState({});
  const [savingId, setSavingId] = useState(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const res = await api.get('/users');
      const list = res.data.data || [];
      setUsers(list);
      const nextForms = {};
      for (const u of list) {
        nextForms[u.id] = { username: u.username || '', password: '' };
      }
      setForms(nextForms);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { load(); }, [load]);

  const handleChange = (id, field, val) => {
    setForms((prev) => ({
      ...prev,
      [id]: { ...(prev[id] || { username: '', password: '' }), [field]: val },
    }));
  };

  const handleSave = async (e, u) => {
    e.preventDefault();
    const f = forms[u.id] || {};
    const newUsername = f.username.trim();
    const newPassword = f.password;

    const payload = {};
    if (newUsername && newUsername !== (u.username || '')) {
      payload.username = newUsername;
    }
    if (newPassword) {
      if (newPassword.length < 6) {
        toast.error('Kata sandi baru minimal 6 karakter');
        return;
      }
      payload.password = newPassword;
    }

    if (Object.keys(payload).length === 0) {
      toast.info('Tidak ada perubahan yang disimpan');
      return;
    }

    setSavingId(u.id);
    try {
      await api.patch(`/users/${u.id}`, payload);
      if (u.id === currentUser?.id) {
        toast.success('Akun Owner berhasil diperbarui.');
      } else {
        toast.success(`Akun ${roleTitle(u)} diperbarui. Sesi kasir terkait otomatis dikeluarkan.`);
      }
      await load();
    } catch (err) {
      toast.error(errorMessage(err));
    } finally {
      setSavingId(null);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-[#0F172A]">Kelola Akun</h1>
        <p className="mt-1 text-sm text-[#64748B]">
          Ubah username atau kata sandi untuk akun Owner, Kasir Alfiamart 1, dan Kasir Alfiamart 2.
          Perubahan pada akun kasir akan langsung mengeluarkan sesi kasir tersebut hingga login ulang.
        </p>
      </div>

      {error && (
        <div className="flex items-center justify-between gap-3 rounded-xl border border-[#FECACA] bg-[#FEF2F2] p-4 text-sm text-[#991B1B]">
          <div className="flex items-center gap-2">
            <AlertCircle size={18} className="text-[#DC2626] shrink-0" />
            <span>{error}</span>
          </div>
          <button type="button" className="btn btn-secondary btn-sm" onClick={load}>Coba Lagi</button>
        </div>
      )}

      {loading ? (
        <div className="p-12 text-center">
          <div className="inline-block h-6 w-6 animate-spin rounded-full border-2 border-[#D6212A] border-t-transparent" />
          <p className="mt-2 text-sm text-[#64748B]">Memuat daftar akun...</p>
        </div>
      ) : (
        <div className="grid gap-4 md:grid-cols-3">
          {users
            .filter((u, idx, arr) =>
              arr.findIndex((x) => x.role === u.role && (x.branch || '') === (u.branch || '')) === idx
            )
            .map((u) => {
            const f = forms[u.id] || { username: '', password: '' };
            const isOwnerAcc = u.role === 'owner';
            const isBusy = savingId === u.id;
            return (
              <form
                key={u.id}
                onSubmit={(e) => handleSave(e, u)}
                className="flex flex-col justify-between rounded-2xl border border-[#E2E8F0] bg-white p-5 shadow-xs space-y-4"
              >
                <div className="space-y-4">
                  <div className="flex items-center justify-between border-b border-[#F1F5F9] pb-3">
                    <div className="flex items-center gap-2.5">
                      <div className={`flex h-10 w-10 items-center justify-center rounded-xl ${
                        isOwnerAcc ? 'bg-[#FEF2F2] text-[#D6212A]' : 'bg-[#EFF6FF] text-[#2563EB]'
                      }`}>
                        {isOwnerAcc ? <ShieldCheck size={20} /> : <Store size={20} />}
                      </div>
                      <div>
                        <h2 className="font-bold text-base text-[#0F172A]">{roleTitle(u)}</h2>
                        <p className="text-xs text-[#64748B]">{u.name}</p>
                      </div>
                    </div>
                  </div>

                  <div>
                    <label htmlFor={`user-${u.id}`} className="label text-xs">Username</label>
                    <div className="relative">
                      <User size={16} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-[#94A3B8]" />
                      <input
                        id={`user-${u.id}`}
                        type="text"
                        className="field !pl-9 text-sm"
                        value={f.username}
                        onChange={(e) => handleChange(u.id, 'username', e.target.value)}
                        required
                      />
                    </div>
                  </div>

                  <div>
                    <label htmlFor={`pass-${u.id}`} className="label text-xs">Kata Sandi Baru (opsional)</label>
                    <div className="relative">
                      <KeyRound size={16} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-[#94A3B8]" />
                      <input
                        id={`pass-${u.id}`}
                        type={showPass[u.id] ? 'text' : 'password'}
                        className="field !pl-9 !pr-9 text-sm"
                        value={f.password}
                        onChange={(e) => handleChange(u.id, 'password', e.target.value)}
                        placeholder="Kosongkan jika tidak diubah"
                      />
                      <button
                        type="button"
                        onClick={() => setShowPass((p) => ({ ...p, [u.id]: !p[u.id] }))}
                        className="absolute right-3 top-1/2 -translate-y-1/2 text-[#94A3B8] hover:text-[#475569] cursor-pointer"
                        aria-label="Tampilkan atau sembunyikan kata sandi"
                      >
                        {showPass[u.id] ? <EyeOff size={16} /> : <Eye size={16} />}
                      </button>
                    </div>
                    <p className="hint mt-1 text-[11px]">Minimal 6 karakter bila diisi.</p>
                  </div>
                </div>

                <button
                  type="submit"
                  disabled={isBusy}
                  className="btn btn-primary w-full"
                >
                  <Save size={15} />
                  <span>{isBusy ? 'Menyimpan…' : 'Simpan Perubahan'}</span>
                </button>
              </form>
            );
          })}
        </div>
      )}
    </div>
  );
}
