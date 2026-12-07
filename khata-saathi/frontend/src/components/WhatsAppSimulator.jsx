import { useEffect, useRef, useState } from "react";
import { Camera, Check, Mic, Send, Square, Volume2, X } from "lucide-react";
import {
  sendOrderAction,
  sendSimulatorPhoto,
  sendSimulatorText,
  sendSimulatorVoice,
} from "../api";

const QUICK_PROMPTS = [
  "Ramesh took 2 kg sugar and oil, ₹180 udhaar",
  "Ramesh paid ₹100",
  "Weekly Report",
  "Prepare Salesman Order",
];

function nowTime() {
  return new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
}

export default function WhatsAppSimulator({ shopName, language, onDataUpdated }) {
  const [messages, setMessages] = useState([
    {
      id: "welcome",
      sender: "bot",
      text: "Namaste! I am Khata Saathi 🙏\nSend a voice note, an expiry photo, or type below to record udhaar, check weekly money, or prepare your salesman order.",
      time: nowTime(),
    },
  ]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [recording, setRecording] = useState(false);
  const [handledOrders, setHandledOrders] = useState({});

  const mediaRecorderRef = useRef(null);
  const chunksRef = useRef([]);
  const fileInputRef = useRef(null);
  const bottomRef = useRef(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  const appendMsg = (msg) => setMessages((prev) => [...prev, { ...msg, id: `${Date.now()}-${Math.random()}`, time: nowTime() }]);

  const handleBotResponse = async (res) => {
    appendMsg({
      sender: "bot",
      text: res.reply_text,
      audioUrl: res.audio_url,
      buttons: res.buttons || [],
      purchaseOrder: res.purchase_order,
    });
    await onDataUpdated?.(res);
  };

  const handleSendText = async (overrideText) => {
    const text = (overrideText ?? input).trim();
    if (!text || loading) return;
    if (!overrideText) setInput("");
    appendMsg({ sender: "user", text });
    setLoading(true);
    try {
      const res = await sendSimulatorText(text);
      await handleBotResponse(res);
    } catch (err) {
      appendMsg({ sender: "bot", text: `⚠️ ${err.message}` });
    } finally {
      setLoading(false);
    }
  };

  const toggleRecording = async () => {
    if (recording) {
      mediaRecorderRef.current?.stop();
      setRecording(false);
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const recorder = new MediaRecorder(stream);
      chunksRef.current = [];
      recorder.ondataavailable = (e) => {
        if (e.data.size > 0) chunksRef.current.push(e.data);
      };
      recorder.onstop = async () => {
        stream.getTracks().forEach((t) => t.stop());
        const blob = new Blob(chunksRef.current, { type: "audio/webm" });
        appendMsg({ sender: "user", text: "🎤 Voice Note sent" });
        setLoading(true);
        try {
          const res = await sendSimulatorVoice(blob);
          if (res.transcript) {
            appendMsg({ sender: "user", text: `📝 "${res.transcript}"` });
          }
          await handleBotResponse(res);
        } catch (err) {
          appendMsg({ sender: "bot", text: `⚠️ ${err.message}` });
        } finally {
          setLoading(false);
        }
      };
      mediaRecorderRef.current = recorder;
      recorder.start();
      setRecording(true);
    } catch {
      appendMsg({ sender: "bot", text: "⚠️ Microphone permission denied or unavailable in this browser." });
    }
  };

  const handlePhotoSelect = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    e.target.value = "";
    const previewUrl = URL.createObjectURL(file);
    appendMsg({ sender: "user", text: `📷 Uploaded expiry photo: ${file.name}`, imageUrl: previewUrl });
    setLoading(true);
    try {
      const res = await sendSimulatorPhoto(file);
      await handleBotResponse(res);
    } catch (err) {
      appendMsg({ sender: "bot", text: `⚠️ ${err.message}` });
    } finally {
      setLoading(false);
    }
  };

  const handleButtonTap = async (btn) => {
    if (handledOrders[btn.order_id] || loading) return;
    setLoading(true);
    try {
      const res = await sendOrderAction(btn.order_id, btn.action);
      setHandledOrders((prev) => ({ ...prev, [btn.order_id]: btn.action }));
      await handleBotResponse(res);
    } catch (err) {
      appendMsg({ sender: "bot", text: `⚠️ ${err.message}` });
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="mx-auto max-w-md overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-xl">
      {/* WhatsApp Header */}
      <div className="flex items-center justify-between bg-[#075E54] px-4 py-3 text-white">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-full bg-emerald-400/20 text-lg font-bold">
            KS
          </div>
          <div>
            <h2 className="text-sm font-semibold leading-tight">Khata Saathi • {shopName}</h2>
            <p className="text-[11px] text-emerald-100">
              {loading ? "typing..." : `online • ${language.toUpperCase()} voice active`}
            </p>
          </div>
        </div>
      </div>

      {/* Chat Area */}
      <div
        className="h-[430px] space-y-3 overflow-y-auto p-3"
        style={{ backgroundColor: "#EFEAE2" }}
      >
        {messages.map((m) => (
          <div
            key={m.id}
            className={`flex flex-col ${m.sender === "user" ? "items-end" : "items-start"}`}
          >
            <div
              className={`max-w-[85%] rounded-xl px-3 py-2 text-sm shadow-sm ${
                m.sender === "user"
                  ? "rounded-tr-none bg-[#D9FDD3] text-slate-900"
                  : "rounded-tl-none bg-white text-slate-900"
              }`}
            >
              {m.imageUrl && (
                <img
                  src={m.imageUrl}
                  alt="Uploaded product"
                  className="mb-2 max-h-40 rounded-lg object-cover"
                />
              )}
              <p className="whitespace-pre-line leading-relaxed">{m.text}</p>

              {m.audioUrl && (
                <div className="mt-2 flex items-center gap-2 rounded-lg bg-slate-100 p-1.5">
                  <Volume2 className="h-4 w-4 shrink-0 text-emerald-700" />
                  <audio controls src={m.audioUrl} className="h-8 w-full" />
                </div>
              )}

              {m.buttons && m.buttons.length > 0 && (
                <div className="mt-2.5 flex gap-2 border-t border-slate-100 pt-2">
                  {m.buttons.map((btn) => {
                    const done = handledOrders[btn.order_id];
                    const isApprove = btn.action === "approve";
                    return (
                      <button
                        key={btn.id}
                        disabled={Boolean(done) || loading}
                        onClick={() => handleButtonTap(btn)}
                        className={`flex flex-1 items-center justify-center gap-1 rounded-lg px-2.5 py-1.5 text-xs font-semibold transition ${
                          done
                            ? "cursor-not-allowed bg-slate-100 text-slate-400"
                            : isApprove
                            ? "bg-emerald-600 text-white hover:bg-emerald-700"
                            : "bg-rose-50 text-rose-700 hover:bg-rose-100"
                        }`}
                      >
                        {isApprove ? <Check className="h-3.5 w-3.5" /> : <X className="h-3.5 w-3.5" />}
                        {btn.title}
                      </button>
                    );
                  })}
                </div>
              )}

              <div className="mt-1 text-right text-[10px] text-slate-400">{m.time}</div>
            </div>
          </div>
        ))}
        <div ref={bottomRef} />
      </div>

      {/* Quick Test Chips */}
      <div className="flex gap-1.5 overflow-x-auto border-t border-slate-100 bg-slate-50 px-3 py-2">
        {QUICK_PROMPTS.map((p) => (
          <button
            key={p}
            onClick={() => handleSendText(p)}
            disabled={loading}
            className="shrink-0 rounded-full border border-emerald-200 bg-white px-2.5 py-1 text-[11px] font-medium text-emerald-800 hover:bg-emerald-50 disabled:opacity-50"
          >
            {p}
          </button>
        ))}
      </div>

      {/* Input Bar */}
      <div className="flex items-center gap-2 border-t border-slate-200 bg-[#F0F2F5] p-2.5">
        <input
          ref={fileInputRef}
          type="file"
          accept="image/*"
          className="hidden"
          onChange={handlePhotoSelect}
        />
        <button
          type="button"
          onClick={() => fileInputRef.current?.click()}
          title="Upload Expiry Photo"
          className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-white text-slate-600 shadow-sm hover:bg-slate-100"
        >
          <Camera className="h-5 w-5" />
        </button>

        <input
          type="text"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && handleSendText()}
          placeholder="Type khata, cash, or report..."
          className="flex-1 rounded-full border border-slate-200 bg-white px-4 py-2 text-sm focus:border-emerald-500 focus:outline-none"
        />

        {input.trim() ? (
          <button
            type="button"
            onClick={() => handleSendText()}
            disabled={loading}
            className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-[#00A884] text-white shadow-sm hover:bg-emerald-700 disabled:opacity-50"
          >
            <Send className="h-4 w-4" />
          </button>
        ) : (
          <button
            type="button"
            onClick={toggleRecording}
            title={recording ? "Stop Recording" : "Record Voice Note"}
            className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-full text-white shadow-sm transition ${
              recording ? "animate-pulse bg-rose-600" : "bg-[#00A884] hover:bg-emerald-700"
            }`}
          >
            {recording ? <Square className="h-4 w-4" /> : <Mic className="h-5 w-5" />}
          </button>
        )}
      </div>
    </div>
  );
}
