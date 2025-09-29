import plotly.graph_objects as go
import os

# static 폴더가 없으면 생성
os.makedirs('static', exist_ok=True)

# 데이터
r = [90, 85, 70, 95, 80, 75, 88, 82]
theta = ['성격', '가치관', '취미', '경제관념', '가족관계', '건강', '외모', '종교']

fig = go.Figure()
fig.add_trace(go.Scatterpolar(
    r=r,
    theta=theta,
    fill='toself',
    name='테스트 데이터',
    line=dict(color='rgba(255,99,71,1)'),
    fillcolor='rgba(255,99,71,0.2)'
))

fig.update_layout(
    polar=dict(
        radialaxis=dict(
            visible=True,
            range=[0, 100],
            tickvals=[0, 20, 40, 60, 80, 100],
            ticktext=['0', '20', '40', '60', '80', '100']
        )
    ),
    showlegend=False,
    margin=dict(t=20, b=20, l=20, r=20),
    title=dict(text='테스트 레이더 차트', font=dict(size=20))
)

# 정적 이미지(PNG) 저장
fig.write_image('static/test_radar.png')

# HTML(iframe용) 저장
fig.write_html('static/test_radar.html')

print('static/test_radar.png, static/test_radar.html 생성 완료!') 