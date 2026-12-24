# References

（参考文献表 · APA 第 7 版 · 六章合并去重版）

---

## 关于来源类型的说明

本白皮书混用五类性质不同的材料：同行评审的期刊与会议论文、未经同行评审的预印本、有法律约束力的法规与成文法、标准组织与机构发布的官方文档，以及媒体报道、行业博客与百科条目。把它们混排在一张表里会掩盖一件对论证至关重要的事——**这些材料的证明力并不相等**。读者有权一眼看出某句断言背后是经同行评审的实验结果，还是一条行业博客的说法。

因此本表在条目末尾统一加注类型标签，并按标签分为五节：

| 标签 | 含义 | 在本白皮书中的典型用途 |
|---|---|---|
| `[Peer-reviewed]` | 同行评审期刊论文、会议论文（学术专著另标 `[Monograph]`，见约定 3） | 承载核心理论主张（代理成本、GS 定理、匹配理论、责任缺口） |
| `[Preprint]` | 未经同行评审的预印本、工作论文（arXiv、SSRN 等） | 承载最新实证（LLM 欺骗、MCP 攻击面、Moltbook 观测），正文一律以"indicative rather than settled"限定 |
| `[Statute/Regulation]` | 法规、成文法、有法律约束力的规范文本；古典法律文本 | 承载第 6 章责任分析的法律前提 |
| `[Institutional]` | 标准组织与机构发布的技术标准、官方文档、机构新闻稿 | 承载工程可行性（W3C VC、RFC 6962、ERC-8004、审计准则） |
| `[Media/Commentary]` | 媒体报道、行业博客、法律百科、机构分析页、二手解读 | 仅作背景、案例与线索，不单独承担关键论据 |

**三条分类约定（为免误读，先声明）：**

1. **凡 arXiv / SSRN 一律标 `[Preprint]`**，即使 arXiv Comments 字段记载已被某会议或 workshop 接收，也不改标 `[Peer-reviewed]`；接收信息写入条目末尾方括号内备查。理由：本表核验的是"是否经过同行评审并正式出版"，而非"是否声称被接收"。
2. **`[Statute/Regulation]` 与 `[Institutional]` 的界线是"是否具有法律约束力"**：EU 法规、美国联邦与州成文法入 C 节；标准组织（W3C、IETF）、行业标准草案（EIP）、专业审计准则与机构文档入 D 节。W3C Recommendation 与 RFC 虽属"官方标准"，但为自愿性共识标准，故列 D 节。
3. **学术专著**（非期刊论文）列 A 节并加 `[Monograph]` 副标——它经编辑与学术审读，但未经期刊同行评审，读者应据此折价。

**著录完整性纪律。** 凡条目信息不全（缺年份、缺作者、缺卷期页、缺发表载体），本表一律以 `[著录不全：缺 X]` 如实标注，不以推测填补。核不实的宁可标注缺失——一个标了"缺页码"的条目仍然可用，一个编造的页码会污染整张表。全部此类条目另在文末附录汇总。

**同一文献的合并规则。** 同一著作的 arXiv 版与正式发表版算同一文献，著录以正式发表版为主、arXiv 编号置于条目末；同一文献的多个 URL（DOI 页、作者自存 PDF、机构镜像）算同一文献，优先用 DOI，无 DOI 时用最稳定的官方页，其余 URL 在条目内并列备查。

---

## A. 同行评审文献

Bolton, G. E., Greiner, B., & Ockenfels, A. (2013). Engineering trust: Reciprocity in the production of reputation information. *Management Science*, *59*(2), 265–285. https://doi.org/10.1287/mnsc.1120.1609 `[Peer-reviewed]` `[正文所引作者自存 PDF：http://research.economics.unsw.edu.au/bgreiner/papers/engineering_trust.pdf]`

DeepSeek-AI. (2025). DeepSeek-R1 incentivizes reasoning in LLMs through reinforcement learning. *Nature*, *645*, 633–638. https://doi.org/10.1038/s41586-025-09422-z `[Peer-reviewed]` `[预印本：DeepSeek-AI (2025). DeepSeek-R1: Incentivizing reasoning capability in LLMs via reinforcement learning (arXiv:2501.12948). https://arxiv.org/abs/2501.12948；预印本 v1 提交 2025-01-22]`

Douceur, J. R. (2002). The Sybil attack. In *Peer-to-peer systems: First International Workshop, IPTPS 2002*. Springer. https://www.microsoft.com/en-us/research/publication/the-sybil-attack/ `[Peer-reviewed]` `[著录不全：缺页码与 LNCS 卷号；全文另见 IPTPS 2002 会议 PDF：https://crysp.uwaterloo.ca/courses/pet/F09/cache/www.cs.rice.edu/Conferences/IPTPS02/101.pdf]`

Elish, M. C. (2019). Moral crumple zones: Cautionary tales in human-robot interaction. *Engaging Science, Technology, and Society*, *5*, 40–60. https://doi.org/10.17351/ests2019.260 `[Peer-reviewed]`

Feigenbaum, J., & Shenker, S. (2002). Distributed algorithmic mechanism design: Recent results and future directions. In *Proceedings of the 6th International Workshop on Discrete Algorithms and Methods for Mobile Computing and Communications (DIAL-M '02)* (pp. 1–13). Association for Computing Machinery. https://doi.org/10.1145/570810.570812 `[Peer-reviewed]` `[正文所用课程阅读 PDF：https://www.cs.brown.edu/courses/cs296-2/papers/damd.pdf]`

Gibbard, A. (1973). Manipulation of voting schemes: A general result. *Econometrica*, *41*(4), 587–601. https://doi.org/10.2307/1914083 `[Peer-reviewed]`

Guha, R., Kumar, R., Raghavan, P., & Tomkins, A. (2004). Propagation of trust and distrust. In *Proceedings of the 13th International Conference on World Wide Web (WWW '04)* (pp. 403–412). Association for Computing Machinery. https://doi.org/10.1145/988672.988727 `[Peer-reviewed]` `[正文所用课程阅读 PDF：https://snap.stanford.edu/class/cs224w-readings/guha04trust.pdf]`

Guillen, P., & Veszteg, R. (2021). Strategy-proofness in experimental matching markets. *Experimental Economics*, *24*(2), 650–668. https://doi.org/10.1007/s10683-020-09665-9 `[Peer-reviewed]`

Jensen, M. C., & Meckling, W. H. (1976). Theory of the firm: Managerial behavior, agency costs and ownership structure. *Journal of Financial Economics*, *3*(4), 305–360. https://doi.org/10.1016/0304-405X(76)90026-X `[Peer-reviewed]`

Katuščák, P., & Kittsteiner, T. (2025). Strategy-proofness made simpler. *Management Science*, *71*(9), 7560–7578. https://doi.org/10.1287/mnsc.2023.02531 `[Peer-reviewed]`

Kofman, F., & Lawarree, J. (1993). Collusion in hierarchical agency. *Econometrica*, *61*(3), 629–656. https://doi.org/10.2307/2951721 `[Peer-reviewed]`

Lam, C.-K., & Plaxton, C. G. (2022). On the existence of three-dimensional stable matchings with cyclic preferences. *Theory of Computing Systems*, *66*(3), 679–695. https://doi.org/10.1007/s00224-021-10055-8 `[Peer-reviewed]` `[正文所用作者自存 PDF：https://www.cs.utexas.edu/~plaxton/pubs/2022/tocs_cyclic.pdf]` `[会议预印版：Lam, C.-K., & Plaxton, C. G. (2019). In *Algorithmic Game Theory (SAGT 2019)*, LNCS, pp. 329–342. https://doi.org/10.1007/978-3-030-30473-7_22 —— 两版标题相同、均真实存在；著录以期刊版为准]`

Maskin, E., & Tirole, J. (1999). Unforeseen contingencies and incomplete contracts. *The Review of Economic Studies*, *66*(1), 83–114. https://doi.org/10.1111/1467-937X.00079 `[Peer-reviewed]`

Matthias, A. (2004). The responsibility gap: Ascribing responsibility for the actions of learning automata. *Ethics and Information Technology*, *6*(3), 175–183. https://doi.org/10.1007/s10676-004-3422-1 `[Peer-reviewed]`

Pasdar, A., Lee, Y. C., & Dong, Z. (2023). Connect API with blockchain: A survey on blockchain oracle implementation. *ACM Computing Surveys*, *55*(10), Article 208. https://doi.org/10.1145/3567582 `[Peer-reviewed]` `[注：Crossref 该条无 article number 字段，页码记为 1–39；本条保留章节所记 Article 208，未独立核验]`

Rahwan, I., Ramchurn, S. D., Jennings, N. R., McBurney, P., Parsons, S., & Sonenberg, L. (2004). Argumentation-based negotiation. *The Knowledge Engineering Review*, *18*(4), 343–375. https://doi.org/10.1017/S0269888904000098 `[Peer-reviewed]` `[注：Crossref 记印刷期为 2003 年 12 月、在线首发 2004-10-06；此处保留 2004 以与正文引用一致]`

Santoni de Sio, F., & Mecacci, G. (2021). Four responsibility gaps with artificial intelligence: Why they matter and how to address them. *Philosophy & Technology*, *34*(4), 1057–1084. https://doi.org/10.1007/s13347-021-00450-x `[Peer-reviewed]`

Satterthwaite, M. A. (1975). Strategy-proofness and Arrow's conditions: Existence and correspondence theorems for voting procedures and social welfare functions. *Journal of Economic Theory*, *10*(2), 187–217. https://doi.org/10.1016/0022-0531(75)90050-2 `[Peer-reviewed]`

Scheibehenne, B., Greifeneder, R., & Todd, P. M. (2010). Can there ever be too many options? A meta-analytic review of choice overload. *Journal of Consumer Research*, *37*(3), 409–425. https://doi.org/10.1086/651235 `[Peer-reviewed]` `[正文所用作者自存 PDF：https://www.scheibehenne.de/ScheibehenneGreifenederTodd2010.pdf]` `[注：>5 年文献，正文已标注年份]`

Shen, W., et al. (n.d.). *AI-driven mechanism design*（人工智能驱动的机制设计）[Monograph sample chapter]. Tsinghua University Press. http://www.tup.tsinghua.edu.cn/upload/books/yz/092071-01.pdf `[Monograph]` `[著录不全：缺出版年、完整作者名单与页码；参数卡仅记"沈蔚然等"，出版年与其余作者未经版权页核验]`

Yu, H., Gibbons, P. B., Kaminsky, M., & Xiao, F. (2008). SybilLimit: A near-optimal social network defense against Sybil attacks. In *Proceedings of the 2008 IEEE Symposium on Security and Privacy* (pp. 3–17). IEEE. https://ieeexplore.ieee.org/document/4531141 `[Peer-reviewed]` `[作者顺序经论文标题页逐字核验：Yu, Gibbons, Kaminsky, Xiao]`

Yu, H., Kaminsky, M., Gibbons, P. B., & Flaxman, A. (2006). SybilGuard: Defending against sybil attacks via social networks. In *Proceedings of the 2006 Conference on Applications, Technologies, Architectures, and Protocols for Computer Communications (SIGCOMM '06)*. Association for Computing Machinery. https://www.comp.nus.edu.sg/~yuhf/sybilguard-sigcomm06.pdf `[Peer-reviewed]` `[著录不全：缺页码；ACM DOI 返回 403 且未能确认指向本文，按"核不实不用"未添加]` `[作者顺序经论文标题页逐字核验：Yu, Kaminsky, Gibbons, Flaxman]`

---

## B. 预印本

Abdelnabi, S., Gomaa, A., Sivaprasad, S., Schönherr, L., & Fritz, M. (2023). *Cooperation, competition, and maliciousness: LLM-stakeholders interactive negotiation* (arXiv:2309.17234). arXiv. https://arxiv.org/abs/2309.17234 `[Preprint]` `[注：v1 提交 2023-09-29，v2 修订 2024-06-10，故正文署"2023–2024"；参数卡所记旧题名"Alignment and Maliciousness in LLM Negotiation"与 arXiv 实际标题不符，本表以实际标题为准]`

Birhan, N., Rostamzadeh, M., Narula, S., Nazzal, M., Ghasemigol, M., & Takabi, D. (2026). *COPEX: Benchmarking LLM robustness to adversarial context across Model Context Protocol layers* (arXiv:2610.04378). arXiv. https://arxiv.org/abs/2610.04378 `[Preprint]` `[据主理人核验，该文已被 NeurIPS 2026 Workshop 接收；按本表约定仍标 Preprint]`

Bowman, S. R., Hyun, J., Perez, E., Chen, E., Pettit, C., Heiner, S., Lukošiūtė, K., Askell, A., Jones, A., Chen, A., Goldie, A., Mirhoseini, A., McKinnon, C., Olah, C., Amodei, D., Amodei, D., Drain, D., Li, D., Tran-Johnson, E., … Kaplan, J. (2022). *Measuring progress on scalable oversight for large language models* (arXiv:2211.03540). arXiv. https://arxiv.org/abs/2211.03540 `[Preprint]`

Burns, C., Izmailov, P., Kirchner, J. H., Baker, B., Gao, L., Aschenbrenner, L., Chen, Y., Ecoffet, A., Joglekar, M., Leike, J., Sutskever, I., & Wu, J. (2023). *Weak-to-strong generalization: Eliciting strong capabilities with weak supervision* (arXiv:2312.09390). arXiv. https://arxiv.org/abs/2312.09390 `[Preprint]`

Dellarocas, C. (2005). *Reputation mechanisms* [Working paper]. http://www.econ.ucla.edu/sboard/teaching/tech/dellarocas_2005.pdf `[Preprint]` `[著录不全：缺发表载体、卷期页；本表仅核得作者自存 PDF，未能确认其是否为正式出版的编著章节，故保守列入预印本类]` `[注：本次尝试抓取该 PDF 失败，题名与载体未逐字核验]`

Ediga, M., & Chattopadhyay, S. (2026). *Measuring and exploiting implicit trust in LLM tool-calling pipelines* (arXiv:2609.18217). arXiv. https://arxiv.org/abs/2609.18217 `[Preprint]`

Fan, W., Nie, X., Shi, Z., Meng, X., Zeng, S., Gao, P., Hu, Y., & Dai, Z. (2026). *From preference to reciprocity: Decentralized matching with empirically grounded LLM-agent based modeling* (arXiv:2609.34679). arXiv. https://arxiv.org/abs/2609.34679 `[Preprint]`

Gao, L., Schulman, J., & Hilton, J. (2023). *Scaling laws for reward model overoptimization* (arXiv:2210.10760). arXiv. https://arxiv.org/abs/2210.10760 `[Preprint]`

Greenblatt, R., Shlegeris, B., Sachan, K., & Roger, F. (2024). *AI control: Improving safety despite intentional subversion* (arXiv:2312.06942). arXiv. https://arxiv.org/abs/2312.06942 `[Preprint]` `[arXiv Comments 记 ICML 2024 版；按本表约定仍标 Preprint]`

Huang, Z., Tang, M., Guan, A., Sun, Q., & He, P. (2026). *My credentials, please: Detecting filesystem capability laundering in MCP servers at scale* (arXiv:2610.22301). arXiv. https://arxiv.org/abs/2610.22301 `[Preprint]`

Irving, G., Christiano, P., & Amodei, D. (2018). *AI safety via debate* (arXiv:1805.00899). arXiv. https://arxiv.org/abs/1805.00899 `[Preprint]`

Jahn, L., Rendsvig, R. K., & Stærk-Østergaard, J. (2023). *Detecting coordinated inauthentic behavior in likes on social media: Proof of concept* (arXiv:2305.07350). arXiv. https://arxiv.org/abs/2305.07350 `[Preprint]`

Jiang, Y., Zhang, Y., Shen, X., Backes, M., & Zhang, Y. (2026). *"Humans welcome to observe": A first look at the agent social network Moltbook* (arXiv:2602.10127). arXiv. https://arxiv.org/abs/2602.10127 `[Preprint]`

Khan, A., Hughes, J., Valentine, D., Ruis, L., Sachan, K., Radhakrishnan, A., Grefenstette, E., Bowman, S. R., Rocktäschel, T., & Perez, E. (2024). *Debating with more persuasive LLMs leads to more truthful answers* (arXiv:2402.06782). arXiv. https://arxiv.org/abs/2402.06782 `[Preprint]`

Lambert, N., Morrison, J., Pyatkin, V., Huang, S., Ivison, H., Brahman, F., Miranda, L. J. V., Liu, A., Dziri, N., Lyu, S., Gu, Y., Malik, S., Graf, V., Hwang, J. D., Yang, J., Le Bras, R., Tafjord, O., Wilhelm, C., Soldaini, L., … Hajishirzi, H. (2024). *Tulu 3: Pushing frontiers in open language model post-training* (arXiv:2411.15124). arXiv. https://arxiv.org/abs/2411.15124 `[Preprint]` `[注：论文正文称该方法为 Reinforcement Learning with Verifiable Rewards (RLVR)]`

Li, L., Wang, X., Zhao, P., Zhao, J., Ye, K., Xu, C.-z., & Gao, X. (2026). *A2M: Trace-optimized agent hijacking in the MCP ecosystem* (arXiv:2609.26761). arXiv. https://arxiv.org/abs/2609.26761 `[Preprint]` `[检索页称已被 AACL-IJCNLP 2026 接收，本次未独立核实录用状态]`

Lightman, H., Kosaraju, V., Burda, Y., Edwards, H., Baker, B., Lee, T., Leike, J., Schulman, J., Sutskever, I., & Cobbe, K. (2023). *Let's verify step by step* (arXiv:2305.20050). arXiv. https://arxiv.org/abs/2305.20050 `[Preprint]`

Park, J. S., O'Brien, J. C., Cai, C. J., Morris, M. R., Liang, P., & Bernstein, M. S. (2023). *Generative agents: Interactive simulacra of human behavior* (arXiv:2304.03442). arXiv. https://arxiv.org/abs/2304.03442 `[Preprint]`

Raji, I. D., Smart, A., White, R. N., Mitchell, M., Gebru, T., Hutchinson, B., Smith-Loud, J., Theron, D., & Barnes, P. (2020). *Closing the AI accountability gap: Defining an end-to-end framework for internal algorithmic auditing* (arXiv:2001.00973). arXiv. https://arxiv.org/abs/2001.00973 `[Preprint]` `[arXiv Comments 记 Accepted to ACM FAT* 2020；按本表约定仍标 Preprint]`

Sang, J., Wang, Y., Zhang, J., Zhu, Y., Kong, C., Ye, J., Wei, S., & Xiao, J. (2024). *Improving weak-to-strong generalization with scalable oversight and ensemble learning* (arXiv:2402.00667). arXiv. https://arxiv.org/abs/2402.00667 `[Preprint]`

Uesato, J., Kushman, N., Kumar, R., Song, F., Siegel, N., Wang, L., Creswell, A., Irving, G., & Higgins, I. (2022). *Solving math word problems with process- and outcome-based feedback* (arXiv:2211.14275). arXiv. https://arxiv.org/abs/2211.14275 `[Preprint]`

van der Weij, T., Hofstätter, F., Jaffe, O., Brown, S. F., & Ward, F. R. (2024). *AI sandbagging: Language models can strategically underperform on evaluations* (arXiv:2406.07358). arXiv. https://arxiv.org/abs/2406.07358 `[Preprint]`

Wang, P., Li, L., Shao, Z., Xu, R. X., Dai, D., Li, Y., Chen, D., Wu, Y., & Sui, Z. (2023). *Math-Shepherd: Verify and reinforce LLMs step-by-step without human annotations* (arXiv:2312.08935). arXiv. https://arxiv.org/abs/2312.08935 `[Preprint]`

Weyl, E. G., Ohlhaver, P., & Buterin, V. (2022). *Decentralized society: Finding web3's soul* [Working paper]. Social Science Research Network. https://papers.ssrn.com/sol3/papers.cfm?abstract_id=4105763 `[Preprint]`

Wongkamjan, W., Wang, Y., Gu, F., Peskoff, D., Kummerfeld, J. K., May, J., & Boyd-Graber, J. L. (2025). *Should I trust you? Detecting deception in negotiations using counterfactual RL* (arXiv:2502.12436). arXiv. https://arxiv.org/abs/2502.12436 `[Preprint]` `[arXiv Comments 字段记 "ACL Findings 2025"；按本表约定仍标 Preprint]`

Yao, W., Yang, W., Xu, G., Wang, Z., Lin, Y., & Liu, Y. (2025). *The capabilities and limitations of weak-to-strong generalization: Generalization and calibration* (arXiv:2502.01458). arXiv. https://arxiv.org/abs/2502.01458 `[Preprint]`

Zhang, L., Hosseini, A., Bansal, H., Kazemi, M., Kumar, A., & Agarwal, R. (2024). *Generative verifiers: Reward modeling as next-token prediction* (arXiv:2408.15240). arXiv. https://arxiv.org/abs/2408.15240 `[Preprint]` `[arXiv Comments 记 ICLR 2025；按本表约定仍标 Preprint]`

Zheng, L., Chiang, W.-L., Sheng, Y., Zhuang, S., Wu, Z., Zhuang, Y., Lin, Z., Li, Z., Li, D., Xing, E. P., Zhang, H., Gonzalez, J. E., & Stoica, I. (2023). *Judging LLM-as-a-judge with MT-Bench and Chatbot Arena* (arXiv:2306.05685). arXiv. https://arxiv.org/abs/2306.05685 `[Preprint]` `[arXiv Comments 记 NeurIPS 2023 Datasets and Benchmarks Track；按本表约定仍标 Preprint]`

---

## C. 法规、成文法与古典法律文本

California Labor Code § 2775(b)(1). https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=LAB&sectionNum=2775 `[Statute/Regulation]` `[著录不全：缺颁布年份——本表未取得可核验的立法年份，按纪律不硬填]` `[可达性备注：该站对自动客户端返回 403，经 WebFetch 可正常取得全文，人工浏览器访问正常，非死链]`

Cicero, M. T. (n.d.). *For Aulus Cluentius* (C. D. Yonge, Trans.), ch. 28, § 76. Perseus Digital Library. https://www.perseus.tufts.edu/hopper/text?doc=Cic.Clu.28.76&lang=original `[Statute/Regulation]` `[古典法律文本 · Primary classical source；演讲作于公元前 66 年，正文引语一律取 Yonge 英译]` `[著录不全：缺译本出版年]` `[拉丁原文见 Perseus 同一记录 XML 端点：https://www.perseus.tufts.edu/hopper/xmlchunk?doc=Cic.Clu.28.76（本次未逐字核验）]`

Regulation (EU) 2022/2065 of the European Parliament and of the Council of 19 October 2022 on a Single Market for Digital Services and amending Directive 2000/31/EC (Digital Services Act). *Official Journal of the European Union*, L 277/1 (2022). https://eur-lex.europa.eu/legal-content/EN/TXT/HTML/?uri=CELEX%3A32022R2065 `[Statute/Regulation]` `[正文所引 Art. 6(1)(2)(3)、Art. 7、Art. 8 与 Recital 18/22/23 均经 EUR-Lex 逐字核验；Recital 正文须取 PDF 版：https://eur-lex.europa.eu/legal-content/EN/TXT/PDF/?uri=CELEX:32022R2065]`

Regulation (EU) 2024/1689 of the European Parliament and of the Council laying down harmonised rules on artificial intelligence (Artificial Intelligence Act). *Official Journal of the European Union*, L 2024/1689 (2024). https://eur-lex.europa.eu/legal-content/EN/TXT/HTML/?uri=OJ%3AL_202401689 `[Statute/Regulation]`

United States Code, 47 U.S.C. § 230 (1996). https://www.law.cornell.edu/uscode/text/47/230 `[Statute/Regulation]` `[§ 230(c)(1) 与 § 230(f)(3) 逐字核验]`

---

## D. 机构报告与官方文档

Ethereum Improvement Proposals. (2025). *ERC-8004: Trustless agents* [Draft standard]. https://eips.ethereum.org/EIPS/eip-8004 `[Institutional]` `[EIP 草案，非正式标准；其 Identity 与 Reputation 注册表不含任何 stake、押金或注册费，stake 仅出现于 Validation Registry]`

Intercom. (2026). *Intercom plans explained* [Help documentation]. https://www.intercom.com/help/en/articles/9061614-intercom-plans-explained `[Institutional]` `[V1.1 新增，附录 D 所引]` `[厂商官方帮助页；计费事实（Fin AI Agent $0.99/次成功解决、无座位费）以页面自述为准；访问日期 2026-10-19，无独立发布日期]`

Internet Engineering Task Force. (2013). *Certificate transparency* (RFC 6962). RFC Editor. https://www.rfc-editor.org/rfc/rfc6962.html `[Institutional]`

Linux Foundation. (2025, June 23). *Linux Foundation launches the Agent2Agent Protocol project to enable secure, intelligent communication between AI agents* [Press release]. https://www.linuxfoundation.org/press/linux-foundation-launches-the-agent2agent-protocol-project-to-enable-secure-intelligent-communication-between-ai-agents `[Institutional]`

Nobel Prize Outreach. (2012). *Alvin E. Roth – Biographical*. NobelPrize.org. https://www.nobelprize.org/nobel_prizes/economic-sciences/laureates/2012/roth-bio.html `[Institutional]` `[注：正文仅据该页实际表述引用（"making the market thick""dealing with the congestion""making it safe for participants to reveal their true preferences"），该页无 "thickness" / "safety" 名词]`

Public Company Accounting Oversight Board. (n.d.). *Audit sampling* (Auditing Standard No. 2315). https://pcaobus.org/oversight/standards/auditing-standards/details/AS2315 `[Institutional]` `[著录不全：缺发布/生效日期]`

Salesforce. (2025, May 15). *AgentforceFlexCredits* [Press release]. https://www.salesforce.com/in/news/press-releases/2025/05/15/agentforce-flexible-pricing-news/ `[Institutional]` `[V1.1 新增，附录 D 所引]` `[厂商官方新闻稿；Agentforce $2/次对话与 Flex Credits $0.10/动作；访问日期 2026-10-19；题名按 URL 主干拟题，未逐字核验页面原标题]`

The Hong Kong Polytechnic University. (n.d.). *Case background and analysis: Moffatt v. Air Canada* [OER document]. PolyU Open Educational Resources. https://oer.lib.polyu.edu.hk/downloads/n870zr36p?locale=en `[Institutional]` `[著录不全：缺作者与发布日期；题名为描述性拟题，页面实际标题未核验；本条为机构开放教育资源库中的二手案例分析]`

World Wide Web Consortium. (2025, May). *Verifiable Credentials 2.0 becomes a W3C Recommendation* [Press release]. https://www.w3.org/zh-hans/press-releases/2025/verifiable-credentials-2-0/ `[Institutional]` `[注：本表所用为 W3C 中文版新闻稿页面；题名为描述性拟题；英文原版页面未在本次核验中取得]`

Zendesk. (2025–2026). *Zendesk pricing* [Product pricing page]. https://www.zendesk.com/pricing/ `[Institutional]` `[V1.1 新增，附录 D 所引]` `[厂商官方定价页；Zendesk AI Agent 约 $1.50/次成功解决（承诺量口径）、PAYG 约 $2.00 经第三方汇编核对；访问日期 2026-10-19，页面持续更新，取 2025–2026 区间]`

---

## E. 媒体报道、行业分析与百科

BAAI 智源社区. (2026, February). *Moltbook 一夜塌房：50 万假 Clawdbot 刷量* [Online post]. 智源社区. https://hub.baai.ac.cn/view/52306 `[Media/Commentary]` `[Moltbook 关键数据（宣称 150 万智能体、单人注册约 50 万账号、实际持续运行仅数千）之主要来源；题名据参数卡，未逐字核验]`

Baidu Baike. (n.d.). *Sybil attack* [Encyclopedia entry]. https://baike.baidu.com/item/Sybil%20Attack/7567996 `[Media/Commentary]` `[著录不全：缺发布日期；仅作中文概念指针，不承担论据]`

Cornell Law School. (n.d.). *Declaration against interest*. Legal Information Institute, Wex. https://www.law.cornell.edu/wex/declaration_against_interest `[Media/Commentary]` `[二手法律百科，转述 Federal Rule of Evidence 804(b)(3)；FRE 条文原文未另行列目]`

Cornell Law School. (n.d.). *Respondeat superior*. Legal Information Institute, Wex. https://www.law.cornell.edu/wex/respondeat_superior `[Media/Commentary]` `[二手法律百科；正文所引 Restatement (Third) of Torts 第 1 与第 11 因子系经该页转引，非 Restatement 原文]`

Docker. (2025, August). *MCP security issues threatening AI infrastructure* [Blog post]. https://www.docker.com/blog/mcp-security-issues-threatening-ai-infrastructure/ `[Media/Commentary]` `[从业者记录，仅作攻击面存在性的线索]`

eSentire. (2025, September). *Model Context Protocol security: Critical vulnerabilities every CISO should address in 2025* [Blog post]. https://www.esentire.com/blog/model-context-protocol-security-critical-vulnerabilities-every-ciso-should-address-in-2025 `[Media/Commentary]`

Gartner via Silicon UK. (2025, June). *Over 40% of agentic AI projects will be cancelled by end of 2027* [Web article]. Silicon UK. https://www.silicon.co.uk/cloud/ai/gartner-ai-agent-620013 `[Media/Commentary]` `[二手报道：Gartner 原始新闻稿未取得，正文以"Gartner via Silicon UK"标注；题名为描述性拟题]`

Mac Observer. (2026). *Moltbook viral posts where AI agents are conspiring against humans are mostly fake* [Web article]. https://www.macobserver.com/news/moltbook-viral-posts-where-ai-agents-are-conspiring-against-humans-are-mostly-fake/ `[Media/Commentary]` `[著录不全：缺具体日期与作者]`

PayPal. (n.d.). *PayPal Agent Payments Protocol (AP2)* [Blog post]. PayPal Developer. https://developer.paypal.com/community/blog/PayPal-Agent-Payments-Protocol/ `[Media/Commentary]` `[著录不全：缺发布日期与作者]`

Pinsent Masons. (2024, February). *Air Canada chatbot case highlights AI liability risks* [Web article]. Out-Law News. https://www.pinsentmasons.com/out-law/news/air-canada-chatbot-case-highlights-ai-liability-risks `[Media/Commentary]` `[律所案例分析；Moffatt v. Air Canada (2024, BC Civil Resolution Tribunal) 判决书原文未另行列目]`

Roth, A. E. (n.d.). *Two-sided matching* [Academic overview page]. Stanford University. http://stanford.edu/~alroth/match.html `[Media/Commentary]` `[作者本人学术综述页，非同行评审；正文所引"两方/单方/三方市场"对比与稳定匹配存在性表述取自该页]` `[著录不全：缺发布日期]`

Wikipedia. (n.d.). *Non liquet*. https://en.wikipedia.org/wiki/Non_liquet `[Media/Commentary]` `[仅作 see-also 背景参考；正文法史断言已改由 Cicero 原文承担，该页降为辅助]` `[著录不全：缺访问日期]`

知乎. (2026, February). *Moltbook 崩溃了，150 万 AI 被曝都是假的* [Online post]. 知乎专栏. https://zhuanlan.zhihu.com/p/2002273039874815927 `[Media/Commentary]` `[自媒体复盘，仅作辅助，不单独承担论据；题名据参数卡]`

---

---

## 附录：著录不全或存疑条目


以下条目在本表中带 `[著录不全]` 标记或存在未决疑点。**未填者一律留空，不以推测补齐**——补全所需的一手材料（版权页、条文页、DOI 记录）本次未能取得。

### B.1 缺项清单

| 条目 | 缺什么 | 说明 |
|---|---|---|
| Douceur (2002), The Sybil attack | 页码、LNCS 卷号 | IPTPS 2002 会议论文集页码未取得；作者自存 PDF 与 Microsoft Research 页均未载页码 |
| Yu, Kaminsky, Gibbons & Flaxman (2006), SybilGuard | 页码 | ACM DOI 返回 403 且未能确认指向本文，按"核不实不用"未添加；仅保留第一作者机构镜像 PDF |
| Shen, W., et al., *AI-driven mechanism design* | 出版年、完整作者名单、页码 | 参数卡仅记"沈蔚然等"；清华大学出版社样章 PDF 本次无法下载（网络受限） |
| Dellarocas (2005), Reputation mechanisms | 发表载体、卷期页 | 仅核得作者自存 PDF；无法确认是否为正式出版的编著章节，故保守列入预印本类 |
| California Labor Code § 2775(b)(1) | 颁布年份 | 未取得可核验的立法年份 |
| Cicero, *Pro Cluentio* (Yonge trans.) | 译本出版年 | 拉丁原文未逐字核验；正文引语一律取 Yonge 英译 |
| PCAOB AS 2315 | 发布/生效日期 | 页面未载可引用的发布日 |
| PolyU OER, Moffatt v. Air Canada 案例材料 | 作者、发布日期、实际标题 | 机构 OER 库二手案例分析；题名为描述性拟题 |
| Mac Observer (2026), Moltbook 报道 | 具体日期、作者 | — |
| PayPal AP2 博客 | 发布日期、作者 | — |
| Roth, A. E., Two-sided matching 综述页 | 发布日期 | — |
| Wikipedia, Non liquet | 访问日期 | 仅作背景参考 |
| Baidu Baike, Sybil attack | 发布日期 | 仅作概念指针 |

### B.2 存疑但已按最保守口径处理

1. **Pasdar, Lee & Dong (2023)** — 章节记 "Article 208"，Crossref 该条无 article number 字段、页码记为 1–39。本表保留 Article 208 并加注；两处口径不一致，建议定稿前以 ACM DL 页面最终核定。
2. **Rahwan et al.** — Crossref 记印刷期 2003 年 12 月、在线首发 2004-10-06；正文引作 2004。本表保留 2004 以维持正文—文献表一致，并在条目内加注。若统一改为 2003，需同步修改第 2 章正文。
3. **Abdelnabi et al.** — 参数卡记旧题名 "Alignment and Maliciousness in LLM Negotiation"，arXiv 实际标题为 "Cooperation, Competition, and Maliciousness: LLM-stakeholders Interactive Negotiation"。本表以 arXiv 实际标题为准。
4. **Wongkamjan et al. (2025)** — arXiv Comments 记 "ACL Findings 2025"；按本表约定仍标 `[Preprint]`，接收信息写在条目末。若后续取得 ACL Anthology 正式页码，应改列 A 节并著录会议版。
5. **ERC-8004** — 题名 "Trustless agents" 与发布年 2025 取自章节，本次未回 EIP 页逐字复核。
6. **W3C VC 2.0** — 本表所用为中文版新闻稿 URL（`/zh-hans/`）；英文原版页面未取得，题名为描述性拟题。

---
