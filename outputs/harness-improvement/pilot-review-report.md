# 5차 기존 이슈 산출물 독립 리뷰 시범 결과

## 검토 기준과 범위

사용자가 선택한 읽기 전용 시범 범위에서 기존 이슈 문서·diff·실행 보고만 검토했다. 메인 에이전트가 검토 대상을 확정하고 독립 에이전트 세 명이 사양·코드 품질·테스트·검증 증거를 검토했다. 실제 제품 소스·Jira·원격 실행 환경에 접속하거나 기존 이슈 자료를 변경하지 않았다. 아래 완료 상태는 보관 자료에 대한 검토 결과이며 현재 제품 상태의 재검증은 아니다.

## OFV7-10095 — 단일 제품 변경 검토

### 확인한 역사적 검증 결과

- [분석 및 계획](../../investigations/OFV7-10095/analysis.md)에서 중복 FDMP가 DD 처리 전에 오류로 종료되어야 하는 요구를 확인했다. [구현 보고](../../investigations/OFV7-10095/implementation-report.md)의 단일 FDMP 정상 처리, 중복 오류 및 기존 순서 오류 테스트 결과가 그 요구와 대응한다.
- [단위 테스트·커버리지 보고](../../investigations/OFV7-10095/evidence/regression-coverage.md) 7~9행에 일반 및 coverage 빌드의 각각 55/55 통과가 기록되었다. [직접 재현 결과](../../investigations/OFV7-10095/evidence/jira-validation.md) 13~14행은 단일 FDMP의 출력 3레코드와 RC10, 중복 FDMP의 RC50·DMP0607E·빈 출력을 기록한다.
- 원격 원본 로그와 실제 현재 소스·설치본은 이번 리뷰의 접근 범위 밖이다. 해당 결과는 당시의 기록으로 유지한다.

### 발견 사항

| 심각도·상태 | 발견 및 영향 | 근거 | 필요한 확인 |
| --- | --- | --- | --- |
| 주요·확인 | 보관된 회귀 테스트 diff에 보고서에서 후속 수정했다고 설명한 이전 호출 횟수 조회 방식이 남아 있다. 이 결과만으로는 55/55 실행에 사용한 최종 assertion과 동일한 스냅샷이라는 근거가 부족하다. | [회귀 테스트 diff](../../investigations/OFV7-10095/evidence/regression-tests.diff) 88·100·110·129행, [커버리지 보고](../../investigations/OFV7-10095/evidence/regression-coverage.md) 24행 | 최종 실행에 사용한 테스트 diff 및 소스 기준의 대응 확인 |
| 주요·확인 | 보관 제품 diff와 후속 PARA 테스트의 기대값 및 파서 변경 커버리지 설명이 서로 다른 변경 시점일 가능성이 있다. 이는 산출물 기준 불일치이며 현재 제품 결함은 미확인 상태다. | [제품 diff](../../investigations/OFV7-10095/evidence/product-review.diff) 230~239행, [테스트 diff](../../investigations/OFV7-10095/evidence/regression-tests.diff) 64~70·201~209행, [커버리지 보고](../../investigations/OFV7-10095/evidence/regression-coverage.md) 18행 | 최종 제품 및 테스트 스냅샷과 실행 결과를 연결 |
| 주요·확인 | 변경 실행 가능 줄 및 필요한 분기의 미실행 항목이 보고되어 있다. 따라서 일반·coverage 테스트 통과와 변경 코드 전체 커버리지 충족은 별개 상태다. | [커버리지 보고](../../investigations/OFV7-10095/evidence/regression-coverage.md) 17~26행 | 미측정 경로와 합의된 제외 조건, 필요 모킹 범위의 확인 |
| 주요·잠정 | 세 이슈의 공통 변경 가운데 다른 두 이슈의 최초 요구사항과 실제 호출부·경계 조건은 지정된 OFV7-10095 자료만으로 완전하게 판단할 수 없다. | [구현 계획](../../investigations/OFV7-10095/implementation-plan.md), [제품 diff](../../investigations/OFV7-10095/evidence/product-review.diff) 24~131·180~208·215~326행 | 다른 이슈의 승인된 사양·변경 근거 및 관련 회귀 테스트 확인 |

**판정:** 해당 FDMP 중복 처리의 역사적인 직접 재현 결과는 요구사항과 일치하며 확인된 제품 결함은 없다. 보관된 diff의 기준 불일치와 미실행 방어 분기가 있어 보관 자료의 변경 전체 검증 완료는 확정할 수 없다.

## OPENFRAME-1060 — Base·Batch 경계 검토

### 확인한 역사적 검증 결과

- [구현 보고](../../investigations/OPENFRAME-1060/implementation-report.md) 143~153행과 [MOD/TRUNC 실행 기록](../../investigations/OPENFRAME-1060/evidence/mod-trunc-job-validation.log)은 NO/YES에 따른 파일·데이터셋 출력, 같은 이름의 출력 교체, 출력 내용 일치 및 실제 쓰기 실패 시 생성된 두 출력 정리 결과를 나타낸다.
- [행 단위 변환 검증](../../investigations/OPENFRAME-1060/evidence/row-write-validation.log) 87~90행에 기존 CSV와 행별 비교 및 종료 시 정리 결과가 있으며 [SAVE/RCVR 기록](../../investigations/OPENFRAME-1060/evidence/rcvr-job-validation.log) 34~75행에는 격리된 복원 시험의 데이터 비교 및 정상 복원 결과가 있다.
- Base와 Batch 보관 staged diff를 해당 구현 단계의 diff와 각각 행 단위 대조하여 일치함을 독립 리뷰어가 확인했다. 이후 RCVR 검증에서 사용한 커밋의 실제 전체 diff와 현재 설치 상태는 검토하지 않았다.

### 발견 사항

| 심각도·상태 | 발견 및 영향 | 근거 | 필요한 확인 |
| --- | --- | --- | --- |
| 주요·변경 확인/영향 잠정 | Base의 기존 ICF 내보내기 심볼의 호출 인터페이스 인자가 변경됐다. Batch의 CTFE 호출 변경은 확인되지만 다른 소비자와 기존 바이너리, 혼합 배포에서의 ABI 호환성은 미확인이다. 실제 설치본 장애 발생으로 판정하지 않는다. | [Base staged diff](../../investigations/OPENFRAME-1060/evidence/staged-base.diff) 9~23·79~95행, [Batch staged diff](../../investigations/OPENFRAME-1060/evidence/staged-batch.diff) 189~190행 | 모든 영향받는 호출부·링크·실제 배포 경계 확인 |
| 주요·잠정 | 첫 출력의 정상 처분 이후 두 번째 출력의 처분 실패 또는 정상 할당 해제 실패 시 일부 출력·잠금 등의 정리 보장 여부가 미확인이다. 실제 쓰기 실패에서의 두 출력 삭제 근거와 별개이다. | [Batch staged diff](../../investigations/OPENFRAME-1060/evidence/staged-batch.diff) 124~158행, [실패 검증 기록](../../investigations/OPENFRAME-1060/evidence/mod-trunc-job-validation.log) 101~115행 | 처분 및 할당 해제의 실제 계약과 부분 실패 조건 검증 |
| 경미·확인 | 기존 계획·설정 설명의 신규 생성만 허용하는 문구와 최종 사용자 승인 후 구현한 덮어쓰기 동작이 불일치한다. | [구현 계획](../../investigations/OPENFRAME-1060/implementation-plan.md) 18~22행, [구현 보고](../../investigations/OPENFRAME-1060/implementation-report.md) 143행, [Batch staged diff](../../investigations/OPENFRAME-1060/evidence/staged-batch.diff) 9·115~118행, [Batch 커밋 메시지 초안](../../investigations/OPENFRAME-1060/commit-message-batch.md) 6~8행 | 최신 승인 결정에 맞게 계획 및 공개 설정 설명을 갱신할 필요가 있음 |
| 주요·검증 범위 미확인 | 서로 다른 시점의 staged 상태 및 후속 커밋 기준, 일부 로그·빌드 결과가 동일 기준인지 전체적으로 확정할 수 없다. gtest/gcov 최종 자료 및 별도 오류 경로의 증거가 부족하다. | [구현 보고](../../investigations/OPENFRAME-1060/implementation-report.md) 163·171~180행, [RCVR 기록](../../investigations/OPENFRAME-1060/evidence/rcvr-job-validation.log) 100~101행 | 최종 소스·배포 기준 및 사용자 검증 범위에 필요한 증거 확인 |

**판정:** 보관 자료는 특정 XSP/Tibero 환경에서의 SAVE/RCVR 및 쓰기 실패 정리 검증을 뒷받침한다. 실제 현재 제품의 호환성·추가 오류 경로 및 그 이후의 변경은 미검증이다. 기존 기록과 현재 확인 가능한 검증 범위를 구분한다.

## 하네스 개선 효과와 적용 결과

단일 제품 사례에서 요구사항 검토와 테스트/검증 증거 검토가 서로 다른 발견 사항을 제시했다. 다중 제품 사례에서는 Base의 공용 인터페이스 변경과 Batch의 호출·오류 처리 경계를 함께 검토하여 별도의 호환성 가설 및 부분 실패 검증 공백을 식별했다.

보관된 자료의 실제 기준 불일치를 확인한 근거로 [common-verification](../../.agents/skills/common-verification/SKILL.md)에 여러 구현·검증 시점의 소스/테스트 스냅샷과 실행 결과 대응을 확인하도록 보완했다. 제품 수정·개별 이슈 보고서 갱신 또는 추가 원격 검증은 이번 시범의 읽기 전용 범위에 해당하지 않는다. 발견 사항은 제품 결함으로 확정된 항목과 문서·증거상 확인된 항목, 추가 확인이 필요한 가설을 구분하였다.
