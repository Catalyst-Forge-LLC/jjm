import { defineFilepressConfig } from 'getfilepress';

const github = 'https://github.com/Catalyst-Forge-LLC/jjm';

export default defineFilepressConfig({
	title: 'JJM',
	description: "JJM makes fixed-choice decisions locally. Replay labeled examples to see which mistakes a review queue could surface before you automate.",
	tagline: 'Just judgment.',
	lede: "Local judgment runtime for developers · alpha",
	url: 'https://jjm.dev',
	author: 'Catalyst Forge LLC',
	logo: '/wordmark.svg',
	ogImage: '/og.png',
	homePage: 'about',
	nav: [
		{ label: 'Home', href: '/' },
		{ label: 'Benchmark', href: '/routing-benchmark' },
		{ label: 'CPU backend', href: '/tfidf' },
		{ label: 'GitHub', href: github, icon: 'github' }
	],
	footerLinks: [
		{ label: 'See the rest of the Catalyst Forge shelf.', href: 'https://catalystforge.com/tools/' },
		{ label: 'GitHub', href: github, icon: 'github' }
	]
});
