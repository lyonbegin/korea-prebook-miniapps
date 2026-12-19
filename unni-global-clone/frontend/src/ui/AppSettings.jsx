import React,{useEffect,useRef,useState} from "react";
import {ChevronRight,ShieldCheck,Trash2,X} from "lucide-react";
import {clearActivityData,readActivities} from "../lib/activityStore";
import {clearApiKey,clearRecent,readAiPreferences,readApiKey,readComparisons,readLikes,readRecent,saveAiPreferences,saveApiKey} from "../lib/platformStore";

const EFFORT_KEY="hitel-tutor-reasoning-effort-v1";
const titles={settings:"AI 연결·음성 설정",account:"계정·동기화",data:"내 기록·개인정보 관리",delete:"기록 전체 삭제"};

export default function AppSettings({panel,onClose,go}){
  const dialog=useRef(null),open=!!titles[panel];
  const[apiKey,setApiKey]=useState(readApiKey),[keyInput,setKeyInput]=useState(""),[preferences,setPreferences]=useState(readAiPreferences),[effort,setEffort]=useState(()=>{try{return localStorage.getItem(EFFORT_KEY)||"low";}catch{return"low";}}),[version,setVersion]=useState(0);
  useEffect(()=>{const element=dialog.current;if(!element)return;if(open&&!element.open)element.showModal();if(!open&&element.open)element.close();if(open){setApiKey(readApiKey());setPreferences(readAiPreferences());setVersion(v=>v+1);}},[open,panel]);
  function updatePreferences(next){setPreferences(next);saveAiPreferences(next);}
  function submitKey(event){event.preventDefault();const value=keyInput.trim();if(!value)return;saveApiKey(value);setApiKey(value);setKeyInput("");}
  const activities=readActivities(),counts={activities:activities.length,likes:readLikes().length,recent:readRecent().length,comparisons:readComparisons().length};
  return <dialog ref={dialog} className="app-settings-dialog" aria-label={titles[panel]||"설정"} onCancel={()=>onClose()} onClick={event=>{if(event.target===dialog.current)onClose();}}>
    <div className="hh-panel" data-version={version}>
      <div className="section-heading"><h2>{titles[panel]||"설정"}</h2><button aria-label="설정 닫기" onClick={onClose}><X/></button></div>
      {panel==="settings"&&<div className="settings-sections">
        <section><h3>AI 연결</h3><p>{apiKey?"이 브라우저에 저장된 AI 연결이 있습니다.":"저장된 AI 연결이 없습니다."}</p>{apiKey?<button className="hh-row" onClick={()=>{clearApiKey();setApiKey("");}}>저장된 AI 연결 삭제<Trash2 size={17}/></button>:<form className="settings-key-form" onSubmit={submitKey}><label>API 키<input type="password" value={keyInput} onChange={event=>setKeyInput(event.target.value)} autoComplete="off" placeholder="기존 HITEL AI 연결 키"/></label><button type="submit" disabled={!keyInput.trim()}>이 브라우저에 연결 저장</button></form>}<small>현재 정적 Pages의 개발용 직접 연결입니다. 실제 운영에서는 서버에서 키를 관리해야 합니다.</small></section>
        <section><h3>음성·답변</h3><label className="settings-toggle"><span><b>AI 답변 자동 읽기</b><small>새 답변이 끝나면 소리 내어 읽습니다.</small></span><input type="checkbox" checked={preferences.autoRead} onChange={event=>updatePreferences({...preferences,autoRead:event.target.checked})}/></label><label className="settings-toggle"><span><b>음성 입력 사용</b><small>리버 대화 입력란에 마이크를 표시합니다.</small></span><input type="checkbox" checked={preferences.voiceInput} onChange={event=>updatePreferences({...preferences,voiceInput:event.target.checked})}/></label><label className="settings-effort">추론 수준<select value={effort} onChange={event=>{setEffort(event.target.value);try{localStorage.setItem(EFFORT_KEY,event.target.value);}catch{}}}><option value="none">낮음</option><option value="low">기본</option><option value="medium">높음</option><option value="high">최고</option></select></label></section>
      </div>}
      {panel==="account"&&<div className="settings-sections"><section className="settings-account"><ShieldCheck size={28}/><h3>현재 이 브라우저에서 이용 중</h3><p>계정 로그인과 기기 간 동기화는 연결되지 않았습니다. 상담·예약 초안·관심 항목은 이 브라우저에만 저장됩니다.</p></section><button className="hh-row" onClick={()=>{onClose();go("/my");}}>내 상담·예약 관리<ChevronRight size={18}/></button><button className="hh-row" onClick={()=>{onClose();go("/ai");}}>리버와 새 상담<ChevronRight size={18}/></button></div>}
      {panel==="data"&&<div className="settings-sections"><section><h3>이 브라우저의 기록</h3><div className="settings-data-counts"><span>상담·예약 <b>{counts.activities}</b></span><span>관심 <b>{counts.likes}</b></span><span>최근 <b>{counts.recent}</b></span><span>비교 <b>{counts.comparisons}</b></span></div><p>예약 요청 초안이 저장돼 있어도 제공처에 접수·확정됐다는 의미는 아닙니다.</p></section><button className="hh-row" onClick={()=>{onClose();go("/my");}}>기록별 후속 액션 관리<ChevronRight size={18}/></button><button className="hh-row" onClick={()=>{clearRecent();setVersion(v=>v+1);}}>최근 본 서비스 기록 삭제<Trash2 size={17}/></button><button className="hh-row settings-danger" onClick={()=>onClose("delete")}>상담·예약 및 MY 기록 전체 삭제<Trash2 size={17}/></button></div>}
      {panel==="delete"&&<div className="settings-sections"><section><h3>모든 MY 기록을 삭제할까요?</h3><p>상담·예약 초안, 관심 항목, 최근 본 서비스와 비교 기록을 삭제합니다. AI 연결과 지역 설정은 유지됩니다. 실제 제공처에 접수된 예약을 취소하는 기능은 아닙니다.</p></section><button className="settings-delete-confirm" onClick={()=>{clearActivityData();onClose();go("/my");}}>이 브라우저의 MY 기록 삭제</button><button className="settings-cancel" onClick={()=>onClose("data")}>삭제하지 않고 기록 관리로 돌아가기</button></div>}
    </div>
  </dialog>;
}
