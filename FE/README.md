# EchoMI Assist — Web (FE)

A4C 심장초음파 분석 연구용 프로토타입의 React 프론트엔드다.

> 본 서비스는 연구용 프로토타입이며 임상 진단 또는 치료 결정에 사용할 수 없다.

## 스택

- React 19 + Vite 7
- React Router 7
- TanStack Query (server state)
- Zustand (upload/form 임시 상태)
- Axios (`src/api/client.js` — Firebase ID Token 자동 첨부)
- Firebase Auth (Google 로그인) / Firebase Hosting

## 실행

```bash
npm install
npm run dev      # http://localhost:5173
npm run build    # dist/
npm run preview
npm run lint
```

## 환경변수

`FE/.env` 에 아래 키가 필요하다. 하나라도 없으면 `getEnv`가 예외를 던진다.

```bash
VITE_BACK_API_URL=http://localhost:8000

VITE_FIREBASE_API_KEY=
VITE_FIREBASE_AUTH_DOMAIN=
VITE_FIREBASE_PROJECT_ID=
VITE_FIREBASE_STORAGE_BUCKET=
VITE_FIREBASE_MESSAGING_SENDER_ID=
VITE_FIREBASE_APP_ID=
```

## 구조

```text
src/
├── api/          # axios 인스턴스, 도메인별 API 함수
├── components/   # 공통 컴포넌트 (Layout, ProtectedRoute, LoadingSpinner)
├── hooks/        # useAuth 등
├── pages/        # 화면 단위 컴포넌트
├── router/       # createBrowserRouter 정의
├── stores/       # Zustand store
├── styles/       # 디자인 토큰 (colors.css)
└── utils/        # getEnv 등
```

화면 정의는 `echomi_service_spec/03_SCREEN_SPEC.md`를 따른다. 사이드바 항목 중
Home 외 단계는 아직 비활성 상태이며 순차적으로 연결한다.

## 배포

Firebase Hosting을 사용한다. `.firebaserc`의 프로젝트를 EchoMI 프로젝트로 지정해야 한다.

```bash
firebase use --add
npm run build
firebase deploy --only hosting
```

배포 후 Hosting 도메인을 백엔드의 `CORS_ORIGINS` 환경변수에 추가해야 API 호출이 통과한다.
