"""원격 추론 어댑터.

segmentation은 자체 NPU 서버, 해석은 외부 VLM API가 담당한다.
두 경우 모두 애플리케이션은 Protocol 인터페이스에만 의존한다.
"""
