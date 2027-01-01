// get the ninja-keys element
const ninja = document.querySelector('ninja-keys');

// add the home and posts menu items
ninja.data = [{
    id: "nav-about",
    title: "About",
    section: "Navigation",
    handler: () => {
      window.location.href = "/";
    },
  },{id: "nav-works-amp-publications",
          title: "Works &amp; Publications",
          description: "",
          section: "Navigation",
          handler: () => {
            window.location.href = "/publications/";
          },
        },{id: "nav-teaching",
          title: "Teaching",
          description: "Educational experience and teaching activities.",
          section: "Navigation",
          handler: () => {
            window.location.href = "/teaching/";
          },
        },{id: "nav-collaborators",
          title: "Collaborators",
          description: "Affiliated with both JSK Robotics Laboratory and EVARL (Evolutionary, deVelopmental, and Adaptive Robotics Laboratory) at The University of Tokyo, with my primary appointment as a Project Assistant Professor at JSK.",
          section: "Navigation",
          handler: () => {
            window.location.href = "/people/";
          },
        },{id: "nav-cv",
          title: "CV",
          description: "",
          section: "Navigation",
          handler: () => {
            window.location.href = "/cv/";
          },
        },{id: "news-our-paper-exploring-the-proprioceptive-potential-of-joint-receptors-using-a-biomimetic-robotic-joint-has-been-published-in-scientific-reports",
          title: 'Our paper “Exploring the proprioceptive potential of joint receptors using a biomimetic robotic...',
          description: "",
          section: "News",},{id: "news-i-received-my-ph-d-in-information-science-and-technology-from-the-university-of-tokyo-i-was-also-selected-as-a-representative-graduate-and-delivered-a-speech-at-the-commencement-ceremony",
          title: 'I received my Ph.D. in Information Science and Technology from The University of...',
          description: "",
          section: "News",},{id: "news-i-have-been-appointed-as-a-project-assistant-professor-in-the-graduate-school-of-information-science-and-technology-the-university-of-tokyo-affiliated-with-the-department-of-creative-informatics",
          title: 'I have been appointed as a Project Assistant Professor in the Graduate School...',
          description: "",
          section: "News",},{id: "news-our-paper-robotic-physical-comparison-of-biologically-motivated-and-counterfactual-sensory-arrangements-using-biomimetic-skin-has-been-published-in-bioinspiration-amp-amp-biomimetics",
          title: 'Our paper “Robotic physical comparison of biologically motivated and counterfactual sensory arrangements using...',
          description: "",
          section: "News",},{id: "news-we-have-4-papers-at-robomech-2026-1-first-authored",
          title: 'We have 4 papers at ROBOMECH 2026 (1 first-authored).',
          description: "",
          section: "News",},{id: "news-we-have-3-papers-at-rsj-2026-1-first-authored",
          title: 'We have 3 papers at RSJ 2026 (1 first-authored).',
          description: "",
          section: "News",},{id: "news-we-have-1-paper-at-iros-2026-first-authored",
          title: 'We have 1 paper at IROS 2026 (first-authored).',
          description: "",
          section: "News",},{id: "news-we-have-1-paper-at-humanoids-2026",
          title: 'We have 1 paper at Humanoids 2026.',
          description: "",
          section: "News",},{id: "news-our-article-生体模倣筋骨格ヒューマノイドから捉え直す接触と受容性-解説記事-has-been-published-in-日本ロボット学会誌",
          title: 'Our article “生体模倣筋骨格ヒューマノイドから捉え直す接触と受容性（解説記事）” has been published in 日本ロボット学会誌.',
          description: "",
          section: "News",},{id: "news-we-have-1-paper-at-robio-2026",
          title: 'We have 1 paper at ROBIO 2026.',
          description: "",
          section: "News",},{
        id: 'social-email',
        title: 'email',
        section: 'Socials',
        handler: () => {
          window.open("mailto:%6D%69%6B%69@%6A%73%6B.%69%6D%69.%69.%75-%74%6F%6B%79%6F.%61%63.%6A%70", "_blank");
        },
      },{
        id: 'social-scholar',
        title: 'Google Scholar',
        section: 'Socials',
        handler: () => {
          window.open("https://scholar.google.com/citations?user=Ce6GqwEAAAAJ", "_blank");
        },
      },{
        id: 'social-x',
        title: 'X',
        section: 'Socials',
        handler: () => {
          window.open("https://twitter.com/Aki_Miki_2401", "_blank");
        },
      },{
        id: 'social-github',
        title: 'GitHub',
        section: 'Socials',
        handler: () => {
          window.open("https://github.com/poyotamu000", "_blank");
        },
      },{
        id: 'social-linkedin',
        title: 'LinkedIn',
        section: 'Socials',
        handler: () => {
          window.open("https://www.linkedin.com/in/akihiro-miki-18641829b", "_blank");
        },
      },{
        id: 'social-youtube',
        title: 'YouTube',
        section: 'Socials',
        handler: () => {
          window.open("https://youtube.com/@AkihiroMiki_Research", "_blank");
        },
      },{
      id: 'light-theme',
      title: 'Change theme to light',
      description: 'Change the theme of the site to Light',
      section: 'Theme',
      handler: () => {
        setThemeSetting("light");
      },
    },
    {
      id: 'dark-theme',
      title: 'Change theme to dark',
      description: 'Change the theme of the site to Dark',
      section: 'Theme',
      handler: () => {
        setThemeSetting("dark");
      },
    },
    {
      id: 'system-theme',
      title: 'Use system default theme',
      description: 'Change the theme of the site to System Default',
      section: 'Theme',
      handler: () => {
        setThemeSetting("system");
      },
    },];
