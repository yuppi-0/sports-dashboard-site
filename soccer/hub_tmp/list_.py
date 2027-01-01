# 英語名|日本語名|Wikipedia(省略時は日本語名)
L="""Kaoru Mitoma|三笘薫
Takefusa Kubo|久保建英
Daichi Kamada|鎌田大地
Ao Tanaka|田中碧|田中碧
Ritsu Doan|堂安律
Takumi Minamino|南野拓実
Kaishu Sano|佐野海舟
Zion Suzuki|鈴木彩艶
Yukinari Sugawara|菅原由勢
Yuito Suzuki|鈴木唯人
Shuto Machino|町野修斗
Ayumu Seko|瀬古歩夢
Hiroki Ito|伊藤洋輝
Joel Chima Fujita|藤田譲瑠チマ
Ayase Ueda|上田綺世
Keito Nakamura|中村敬斗
Daizen Maeda|前田大然
Takehiro Tomiyasu|冨安健洋
Erling Haaland|アーリング・ハーランド
Mohamed Salah|モハメド・サラー
Bukayo Saka|ブカヨ・サカ
Cole Palmer|コール・パーマー
Declan Rice|デクラン・ライス
Bruno Fernandes|ブルーノ・フェルナンデス|ブルーノ・フェルナンデス (1994年生のサッカー選手)
Virgil van Dijk|フィルジル・ファン・ダイク
Alexander Isak|アレクサンデル・イサク
Florian Wirtz|フロリアン・ヴィルツ
Martin Ødegaard|マルティン・ウーデゴール
Gabriel Magalhães|ガブリエウ・マガリャンイス
Rayan Cherki|ラヤン・シェルキ
Kylian Mbappé|キリアン・エムバペ
Vinícius Júnior|ヴィニシウス・ジュニオール
Jude Bellingham|ジュード・ベリンガム
Lamine Yamal|ラミン・ヤマル
Pedri|ペドリ
Raphinha|ハフィーニャ
Robert Lewandowski|ロベルト・レヴァンドフスキ
Julián Álvarez|フリアン・アルバレス
Federico Valverde|フェデリコ・バルベルデ
Thibaut Courtois|ティボ・クルトワ
Harry Kane|ハリー・ケイン
Michael Olise|マイケル・オリーセ
Luis Díaz|ルイス・ディアス|ルイス・ディアス (1997年生のサッカー選手)
Jamal Musiala|ジャマル・ムシアラ
Joshua Kimmich|ヨシュア・キミッヒ
Lautaro Martínez|ラウタロ・マルティネス
Kenan Yildiz|ケナン・ユルドゥズ
Nico Paz|ニコ・パス
Scott McTominay|スコット・マクトミネイ
Ousmane Dembélé|ウスマン・デンベレ
Khvicha Kvaratskhelia|フヴィチャ・クヴァラツヘリア
Achraf Hakimi|アクラフ・ハキミ
Vitinha|ヴィチーニャ
Gianluigi Donnarumma|ジャンルイジ・ドンナルンマ"""
P=[(x.split("|")+[x.split("|")[1]])[:3] for x in L.split("\n")]
