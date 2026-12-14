import { useEffect, useRef, useState } from 'react';
import { AlertCircle, Bot, MessageSquarePlus, RefreshCw, Send, Sparkles, UserRound } from 'lucide-react';
import { getChatSession, sendChatMessage } from '../api/ai.js';
import { errorMessage } from '../api/client.js';
import { rupiah } from '../format.js';
import { UUID_PATTERN, startNewSession } from './chatSession.js';

function ActionPreview({ action }) {
  if (!action || !['price_proposal', 'price_revert'].includes(action.type)) return null;

  const isRevert = action.type === 'price_revert';
  const currentPrice = isRevert ? action.current_price : action.old_price;
  const proposedPrice = isRevert ? action.revert_to_price : action.new_price;

  return (
    <div className="mt-3 rounded-lg border border-[#FDE68A] bg-[#FFFBEB] p-3 text-sm">
      <div className="flex items-center gap-2 font-semibold text-[#92400E]">
        <Sparkles size={16} />
        Pratinjau usulan harga
      </div>
      <p className="mt-2 font-semibold text-[#1E293B]">{action.name || 'Produk'}</p>
      <div className="mt-1 flex flex-wrap gap-x-4 gap-y-1 text-[#475569]">
        <span>Harga saat ini: {Number.isFinite(currentPrice) ? rupiah(currentPrice) : 'Tidak tersedia'}</span>
        <span>Usulan: {Number.isFinite(proposedPrice) ? rupiah(proposedPrice) : 'Tidak tersedia'}</span>
      </div>
      <p className="mt-2 text-xs text-[#78350F]">
        Usulan AI tidak mengubah harga. Tinjau kembali dan lakukan perubahan melalui Katalog Owner.
      </p>
    </div>
  );
}

function MessageSources({ sources }) {
  if (!Array.isArray(sources) || sources.length === 0) return null;

  return (
    <div className="mt-3 border-t border-slate-200 pt-2">
      <p className="mb-1 text-xs font-semibold text-slate-500">Sumber</p>
      <ul className="space-y-1">
        {sources.map((source, index) => (
          <li key={`${source.id || source.title || 'source'}-${index}`} className="text-xs text-slate-600">
            {source.title || source.id || 'Sumber'}
            {source.type ? <span className="ml-1 text-slate-400">({source.type})</span> : null}
          </li>
        ))}
      </ul>
    </div>
  );
}

function ChatMessage({ message }) {
  const isOwner = message.role === 'user';

  return (
    <article className={`flex gap-2.5 ${isOwner ? 'flex-row-reverse' : ''}`}>
      <div className={`flex h-8 w-8 shrink-0 items-center justify-center rounded-full ${
        isOwner ? 'bg-[#FDECEC] text-brand' : 'bg-slate-100 text-slate-600'
      }`}>
        {isOwner ? <UserRound size={16} /> : <Bot size={17} />}
      </div>
      <div className={`max-w-[88%] rounded-2xl px-4 py-3 ${
        isOwner ? 'rounded-tr-sm bg-brand text-white' : 'rounded-tl-sm border border-slate-200 bg-white text-slate-800'
      }`}>
        <p className="whitespace-pre-wrap break-words text-sm leading-relaxed">{message.content}</p>
        {!isOwner && message.fallback ? (
          <p className="mt-2 text-xs font-semibold text-amber-700">Jawaban cadangan</p>
        ) : null}
        {!isOwner ? <MessageSources sources={message.sources} /> : null}
        {!isOwner ? <ActionPreview action={message.action} /> : null}
      </div>
    </article>
  );
}

export default function OwnerChat({ ownerId }) {
  const [session, setSession] = useState(null);
  const [messages, setMessages] = useState([]);
  const [draft, setDraft] = useState('');
  const [loadingHistory, setLoadingHistory] = useState(true);
  const [sending, setSending] = useState(false);
  const [error, setError] = useState('');
  const listRef = useRef(null);
  const textareaRef = useRef(null);
  const shouldFollowMessages = useRef(true);
  const storageKey = `src_ai_chat_session_${ownerId}`;

  useEffect(() => {
    try {
      const savedSessionId = localStorage.getItem(storageKey);
      if (savedSessionId && UUID_PATTERN.test(savedSessionId)) {
        setSession({ id: savedSessionId, fresh: false });
      } else {
        const id = startNewSession(localStorage, storageKey);
        setSession({ id, fresh: true });
      }
    } catch {
      setError('Tidak dapat menyiapkan percakapan di browser ini.');
      setLoadingHistory(false);
    }
  }, [storageKey]);

  useEffect(() => {
    if (!session) return undefined;
    let active = true;

    if (session.fresh) {
      setMessages([]);
      setLoadingHistory(false);
      return () => { active = false; };
    }

    setLoadingHistory(true);
    setError('');
    getChatSession(session.id)
      .then((data) => {
        if (active) setMessages(Array.isArray(data.messages) ? data.messages : []);
      })
      .catch((err) => {
        if (!active) return;
        if (err.response?.status === 404) {
          try {
            const id = startNewSession(localStorage, storageKey);
            setSession({ id, fresh: true });
            setMessages([]);
          } catch {
            setError('Tidak dapat membuat percakapan baru.');
          }
          return;
        }
        setError(errorMessage(err));
      })
      .finally(() => {
        if (active) setLoadingHistory(false);
      });

    return () => { active = false; };
  }, [session, storageKey]);

  useEffect(() => {
    if (!shouldFollowMessages.current || messages.length === 0 || !listRef.current) return;
    const list = listRef.current;
    list.scrollTop = list.scrollHeight;
  }, [messages, sending]);

  const reloadHistory = async () => {
    if (!session) return;
    setLoadingHistory(true);
    setError('');
    try {
      const data = await getChatSession(session.id);
      setMessages(Array.isArray(data.messages) ? data.messages : []);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setLoadingHistory(false);
    }
  };

  const handleNewSession = () => {
    if (!session || loadingHistory || sending) return;
    try {
      const id = startNewSession(localStorage, storageKey);
      shouldFollowMessages.current = true;
      setSession({ id, fresh: true });
      setMessages([]);
      setError('');
      textareaRef.current?.focus();
    } catch {
      setError('Tidak dapat membuat percakapan baru.');
    }
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    const message = draft.trim();
    if (!message || !session || sending || message.length > 500) return;

    setSending(true);
    setError('');
    try {
      const data = await sendChatMessage({ message, sessionId: session.id });
      setMessages((current) => [
        ...current,
        { role: 'user', content: message },
        {
          role: 'assistant',
          content: data.reply,
          intent: data.intent,
          confidence: data.confidence,
          action: data.action,
          sources: data.sources,
          fallback: data.fallback,
        },
      ]);
      setDraft('');
      textareaRef.current?.focus();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setSending(false);
    }
  };

  return (
    <section className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm" aria-labelledby="chat-title">
      <div className="flex items-center justify-between gap-3 border-b border-slate-200 px-4 py-3 sm:px-5">
        <div className="flex items-center gap-3">
          <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-[#FDECEC] text-brand">
            <Bot size={21} />
          </span>
          <div>
            <h2 id="chat-title" className="font-bold text-slate-900">Chat dengan Asisten</h2>
            <p className="text-xs text-slate-500">Tanyakan produk, penjualan, atau panduan aplikasi.</p>
          </div>
        </div>
        <div className="flex shrink-0 items-center gap-2">
          {/* min-w-max, bukan w-auto: lebar .btn-icon di index.css (di luar @layer) tidak bisa ditimpa utilitas w-*. */}
          <button
            type="button"
            className="btn-icon gap-1.5 text-sm font-semibold disabled:opacity-50 sm:min-w-max sm:px-3"
            onClick={handleNewSession}
            disabled={!session || loadingHistory || sending}
            aria-label="Mulai sesi baru"
            title="Mulai sesi baru (riwayat lama tetap tersimpan)"
          >
            <MessageSquarePlus size={16} />
            <span className="hidden sm:inline">Sesi baru</span>
          </button>
          <button
            type="button"
            className="btn-icon disabled:opacity-50"
            onClick={reloadHistory}
            disabled={!session || loadingHistory || sending}
            aria-label="Muat ulang percakapan"
            title="Muat ulang percakapan"
          >
            <RefreshCw size={16} className={loadingHistory ? 'animate-spin' : ''} />
          </button>
        </div>
      </div>

      <div
        ref={listRef}
        onScroll={(event) => {
          const list = event.currentTarget;
          shouldFollowMessages.current = list.scrollHeight - list.scrollTop - list.clientHeight < 160;
        }}
        className="h-[min(55vh,32rem)] min-h-64 space-y-4 overflow-y-auto bg-slate-50/70 p-4 sm:p-5"
        aria-live="polite"
        aria-label="Riwayat percakapan"
      >
        {loadingHistory ? (
          <p className="py-8 text-center text-sm text-slate-500" role="status">Memuat percakapan…</p>
        ) : messages.length === 0 ? (
          <div className="mx-auto flex h-full max-w-sm flex-col items-center justify-center text-center">
            <span className="mb-3 flex h-12 w-12 items-center justify-center rounded-full bg-white text-brand shadow-sm">
              <Sparkles size={22} />
            </span>
            <p className="font-semibold text-slate-800">Mulai percakapan</p>
            <p className="mt-1 text-sm text-slate-500">Contoh: “Berapa omzet kemarin?” atau “Bagaimana cara impor produk?”</p>
          </div>
        ) : (
          messages.map((message, index) => (
            <ChatMessage key={message.id || `${message.role}-${message.created_at || index}-${index}`} message={message} />
          ))
        )}
        {sending ? (
          <p className="flex items-center gap-2 text-sm text-slate-500" role="status">
            <span className="h-2 w-2 animate-pulse rounded-full bg-brand" />
            Asisten sedang menyiapkan jawaban…
          </p>
        ) : null}
      </div>

      <div className="border-t border-slate-200 p-4 sm:p-5">
        {error ? (
          <div className="mb-3 flex items-start gap-2 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-800" role="alert">
            <AlertCircle size={17} className="mt-0.5 shrink-0" />
            <span>{error}</span>
          </div>
        ) : null}
        <form onSubmit={handleSubmit}>
          <label htmlFor="owner-ai-message" className="sr-only">Pesan untuk asisten</label>
          <div className="flex items-end gap-2">
            <textarea
              ref={textareaRef}
              id="owner-ai-message"
              className="field min-h-[44px] max-h-36 resize-y"
              rows={2}
              maxLength={500}
              value={draft}
              onChange={(event) => setDraft(event.target.value)}
              placeholder="Tulis pertanyaan…"
              disabled={!session || loadingHistory || sending}
              onKeyDown={(event) => {
                if (event.key === 'Enter' && !event.shiftKey) {
                  event.preventDefault();
                  event.currentTarget.form?.requestSubmit();
                }
              }}
            />
            <button
              type="submit"
              className="btn btn-primary shrink-0"
              disabled={!session || loadingHistory || sending || !draft.trim()}
              aria-label="Kirim pesan"
            >
              <Send size={17} />
              <span className="hidden sm:inline">{sending ? 'Mengirim' : 'Kirim'}</span>
            </button>
          </div>
          <div className="mt-1.5 flex justify-between gap-3 text-xs text-slate-500">
            <span>Enter untuk mengirim · Shift+Enter untuk baris baru</span>
            <span>{draft.length}/500</span>
          </div>
        </form>
      </div>
    </section>
  );
}
